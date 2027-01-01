import struct
import zlib

import pytest
from conftest import EVE, Safe, order
from sqlalchemy import delete, select, text, update

from eavekit_sponsor import card
from eavekit_sponsor import cards as made
from eavekit_sponsor.store import cards, orders, pulse
from eavekit_sponsor.told import NICK


def tick(lab):
    with lab.site.session() as db:
        lab.kit.plugins[0].fetch(db)


def rows(lab):
    with lab.site.session() as db:
        return [dict(r._mapping) for r in db.execute(select(cards).order_by(cards.c.id))]


@pytest.fixture
def on(lab):
    lab.site.stored |= {"sponsor_card": "2026-12-25", "sponsor_card_at": "https://admin.example.com/"}
    return lab


def seen(owner):
    return owner.get("/admin/sponsor").json()["cards"]


def path(link):
    return link.removeprefix("https://admin.example.com")


# ---------- 画 ----------
def cells(png):
    """从 PNG 里取回小格子上的颜色。"""
    assert struct.unpack(">IIBBBBB", png[16:29]) == (1920, 1200, 8, 2, 0, 0, 0)
    size = struct.unpack(">I", png[33:37])[0]
    raw, line = zlib.decompress(png[41:41 + size]), 1920 * 3 + 1
    return [[raw[y * 8 * line + 1 + x * 24:y * 8 * line + 4 + x * 24] for x in range(240)] for y in range(150)]


def test_draw():
    one, two = cells(card.draw("小明", "2026-12-25")), cells(card.draw("小红", "2026-12-25"))
    where = [(x, y) for y in range(150) for x in range(240) if one[y][x] != two[y][x]]
    assert where and all(12 <= x < 130 and 30 <= y < 56 for x, y in where)  # 只有名字那一行不一样
    assert card.NAME in {c for row in one for c in row}


def test_sign():
    """落款由站长填，不填只有日期；太长的截掉，不能画到卡外面。"""
    bare, mine = cells(card.draw("小明", "2026-12-25")), cells(card.draw("小明", "2026-12-25", "屋檐🎉"))
    where = [(x, y) for y in range(150) for x in range(240) if bare[y][x] != mine[y][x]]
    assert where and all(72 <= x < 101 and 129 <= y < 144 for x, y in where)
    assert card.signed("2026-12-25", "一二三四五六七八九十一二三四") == "2026.12.25 一二三四五六七八九十一二"
    assert card.signed("2026-12-25", "屋" * 100_000) == "2026.12.25 " + "屋" * 12
    assert card.signed("", "屋檐") == "屋檐" and card.signed("2026-12-25", " ") == "2026.12.25"


def test_says_when_unsigned(on, owner):
    assert owner.get("/admin/sponsor").json()["by"] == ""
    on.site.stored["sponsor_card_by"] = "屋檐"
    assert owner.get("/admin/sponsor").json()["by"] == "屋檐"


def test_long_names_get_smaller():
    assert card.lines("小明") == (2, ["小明"])
    big, got = card.lines("一二三四五六七八九十一二三四五六七八九十")
    assert big == 1 and [len(x) for x in got] == [9, 9, 2]


def test_letters():
    assert card.tidy(" 小明🎉 ♥ ") == "小明 ♥" and card.lacks("小明A1、é") == "" and card.lacks("ᕙ") == "ᕙ"


# ---------- 发 ----------
def test_sends_one_card_once(on, afdian):
    c = on.client(None)
    on.site.stored["sponsor_card_tiers"] = ["66 感谢卡"]
    afdian.orders = [order("20261225010000", amount="66.00"), order("20261225020000", amount="65.99"), order("20261225030000", amount="66.00", month=2),
                     order("20261224030000", amount="66.00")]
    tick(on)
    tick(on)
    (told,) = afdian.told
    assert told["recipient"] == "secret-user" and told["content"].startswith("谢谢你")
    link = told["content"].split("\n")[1]
    got = c.get(path(link))
    assert got.status_code == 200 and got.headers["content-type"] == "image/png" and got.headers["x-robots-tag"] == "noindex"
    assert got.content == card.draw("爱点灯的人", "2026-12-25")
    on.site.stored["sponsor_card_by"] = "屋檐"
    assert c.get(path(link)).content == card.draw("爱点灯的人", "2026-12-25", "屋檐")
    assert c.get("/sponsor/card/guess.png").status_code == 404
    (one,) = rows(on)
    assert one["state"] == "sent" and one["who"] is None


def test_off_by_default(lab, afdian):
    afdian.orders = [order(amount="66.00")]
    tick(lab)
    assert afdian.told == [] and rows(lab) == []


def test_quiet_people_still_get_theirs(on, afdian, content):
    """不公开的不上名单，卡照送，名字用留言里写的，没写用昵称。"""
    on.site.stored |= {"sponsor_blank": NICK, "sponsor_auto": True}
    afdian.orders = [order("20261225010000", "不公开", "66.00"), order("20261225020000", "名单：小乙", "66.00")]
    tick(on)
    assert len(afdian.told) == 2 and "爱点灯" not in content.text and "小乙" in content.text
    assert [x["name"] for x in seen(on.client("sponsor:manage"))] == ["小乙", "爱点灯的人"]


def test_odd_names_wait(on, owner, afdian):
    afdian.nicks |= {"b": "ᕙ小瓦", "c": "官方客服"}
    afdian.orders = [order("20261225010000", amount="66.00", user_id="b"), order("20261225020000", amount="66.00", user_id="c"),
                     order("20261225030000", amount="66.00", user_id="nobody")]
    tick(on)
    assert afdian.told == [] and [x["state"] for x in seen(owner)] == ["wait"] * 3
    one = seen(owner)[2]
    assert "ᕙ" in one["why"] and one["link"] == ""
    assert on.client(None).get(f"/sponsor/card/{rows(on)[0]['key']}.png").status_code == 404
    assert owner.post(f"/admin/sponsor/card/{one['id']}/send", json={"name": "ᕙ小瓦"}).status_code == 422
    assert owner.post(f"/admin/sponsor/card/{one['id']}/send", json={"name": "小瓦"}).json() == {"ok": True}
    assert afdian.told[0]["recipient"] == "b"
    assert owner.post(f"/admin/sponsor/card/{one['id']}/send", json={"name": "小瓦"}).status_code == 409
    with on.site.session() as db:
        assert on.kit.plugins[0].book.troubles(db) == {"sponsor cards": "有 2 张感谢卡待处理"}


@pytest.mark.parametrize("telling,state", [
    ((200, {}, '{"ec":400001,"em":"no"}'), "failed"), ((403, {}, ""), "failed"), ((502, {}, ""), "unsure"), ((408, {}, ""), "unsure"), ((200, {}, "<html>"), "unsure"),
    ("断", "unsure"),
])
def test_failures_show_and_never_repeat(on, owner, afdian, telling, state):
    afdian.telling = telling
    afdian.orders = [order("20261225010000", amount="66.00"), order("20261225020000", amount="66.00")]
    tick(on)
    assert len(afdian.told) == 1  # 一张没成就先停
    assert [x["state"] for x in seen(owner)] == ["ready", state] and seen(owner)[1]["why"]
    assert owner.post("/admin/sponsor/card/1/send", json={"name": "小乙"}).status_code == 502
    afdian.telling = None
    tick(on)
    assert len(afdian.told) == 3 and [x["state"] for x in rows(on)] == [state, "sent"]  # 没成的那张不自己再发
    assert owner.post("/admin/sponsor/card/1/send", json={"name": "小乙"}).json() == {"ok": True}
    assert [x["state"] for x in rows(on)] == ["sent", "sent"]


def test_stopped_halfway(on, owner, afdian, monkeypatch):
    """发的时候进程没了：重启后只提醒，不再发。"""
    afdian.orders = [order(amount="66.00")]
    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr("eavekit_sponsor.afdian.Afdian.tell", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))
        tick(on)
    tick(on)
    assert afdian.told == []
    assert rows(on)[0]["state"] == "unsure"


def test_done_and_drop(on, owner, afdian):
    afdian.telling = (200, {}, '{"ec":400001}')
    afdian.orders = [order(amount="66.00")]
    tick(on)
    (one,) = seen(owner)
    assert owner.post("/admin/sponsor/card/1/done").json() == {"ok": True}
    assert on.client(None).get(path(one["link"])).status_code == 200
    assert owner.post("/admin/sponsor/card/1/drop").json() == {"ok": True}
    assert on.client(None).get(path(one["link"])).status_code == 404
    assert rows(on)[0]["name"] is None and seen(owner) == []
    tick(on)
    assert len(rows(on)) == 1


def test_try_it_on_yourself(on, owner, afdian):
    on.site.stored["sponsor_card"] = ""  # 打开之前就能试
    assert owner.post("/admin/sponsor/card/try").json() == {"ok": True}
    assert afdian.told[0]["recipient"] == "user-x"
    afdian.telling = (200, {}, '{"ec":400001}')
    got = owner.post("/admin/sponsor/card/try")
    assert got.status_code == 502 and "400001" in got.json()["detail"]
    on.site.stored["sponsor_card_at"] = ""
    assert owner.post("/admin/sponsor/card/try").status_code == 422


def test_says_why_and_keeps_tests_apart(on, owner, afdian, caplog):
    """爱发电的说明给站长看，账号、令牌、内容都盖掉；测试的单独标出来，不算待处理。"""
    afdian.telling = (200, {}, '{"ec":400001,"em":"params incomplete","data":{"explain":"recipient user-x is token-x ' + "a" * 32 + '","debug":{"kv_string":"token-x"}}}')
    got = owner.post("/admin/sponsor/card/try").json()["detail"]
    assert "400001" in got and "params incomplete，recipient … is … …" in got
    (one,) = seen(owner)
    assert one["test"] is True and one["said"].startswith("params incomplete") and "token-x" not in repr(rows(on)) + caplog.text
    with on.site.session() as db:
        assert on.kit.plugins[0].book.troubles(db) == {}
    afdian.orders = [order(amount="66.00")]
    tick(on)
    assert [x["test"] for x in seen(owner)] == [False, True]
    with on.site.session() as db:
        assert "1 张" in on.kit.plugins[0].book.troubles(db)["sponsor cards"]


def test_needs_an_address(on, owner, afdian):
    on.site.stored["sponsor_card_at"] = "http://x"
    assert "https" in owner.get("/admin/sponsor").json()["missing"]
    tick(on)
    assert afdian.asked == []


def test_nothing_private_is_kept(on, afdian, caplog):
    afdian.telling = (200, {}, '{"ec":400001}')
    afdian.orders = [order(amount="66.00")]
    tick(on)
    with on.site.session() as db:
        kept = repr(db.execute(text("SELECT * FROM sponsor_cards")).all()) + repr(db.execute(text("SELECT * FROM plugin_migrations")).all()) + caplog.text
    assert "secret-user" not in kept and "爱点灯" not in kept


# ---------- 退回备份、换主密钥 ----------
HOUR = 3600_000


def everything_on(lab, afdian):
    lab.site.stored |= {"sponsor_blank": NICK, "sponsor_auto": True}
    afdian.orders = [order("20261225010000", amount="66.00")]


def restore(lab, saved):
    with lab.site.session() as db:
        for table, kept in saved.items():
            db.execute(delete(table))
            if kept:
                db.execute(table.insert(), kept)
        db.commit()


def save(lab):
    with lab.site.session() as db:
        return {x: [dict(r._mapping) for r in db.execute(select(x))] for x in (orders, cards, pulse)}


@pytest.mark.parametrize("minutes,restarted", [(300, False), (300, True), (1, True), (20, True)])
def test_old_backup_sends_nothing_again(on, owner, afdian, content, minutes, restarted):
    everything_on(on, afdian)
    paid, afdian.orders = afdian.orders, []
    tick(on)
    saved, before = save(on), content.text
    afdian.orders = paid
    tick(on)
    assert len(afdian.told) == 1 and "爱点灯" in content.text
    owner.post("/admin/sponsor/1/down")
    on.now[0] = EVE + minutes * 60_000
    restore(on, saved)
    on.kit.plugins[0].book.met = not restarted
    for _ in range(3):
        tick(on)
        on.now[0] += 600_000
    assert len(afdian.told) == 1 and content.text == before
    got = owner.get("/admin/sponsor").json()
    assert "请核对" in got["waiting"][0]["doubts"][0] and "请核对" in got["cards"][0]["why"]
    afdian.orders.append(order("20261225090000", "名单：小乙", "66.00"))  # 之后新来的照常
    tick(on)
    assert len(afdian.told) == 2 and "小乙" in content.text


def test_backup_taken_while_they_were_queued(on, afdian, content):
    """备份那一刻还排着，后来办完了。退回去以后不能接着办。"""
    everything_on(on, afdian)
    on.site.stored["sponsor_auto"] = False
    afdian.telling = (200, {}, '{"ec":1}')
    tick(on)
    with on.site.session() as db:
        db.execute(update(cards).values(state="ready"))
        db.commit()
    saved, before = save(on), content.text
    on.site.stored["sponsor_auto"], afdian.telling, asked = True, None, len(afdian.told)
    on.now[0] = EVE + 5 * HOUR
    restore(on, saved)
    tick(on)
    assert len(afdian.told) == asked and content.text == before and rows(on)[0]["state"] == "wait"


def test_new_master_key_sends_nothing_again(on, owner, afdian, content, monkeypatch):
    everything_on(on, afdian)
    tick(on)
    owner.post("/admin/sponsor/1/down")
    before, old = content.text, Safe.tag
    monkeypatch.setattr(Safe, "tag", lambda self, use, value: old(self, f"new{use}", value))
    tick(on)
    tick(on)
    assert len(afdian.told) == 1 and content.text == before and len(rows(on)) == 2


def test_first_run_asks_about_what_was_there(on, afdian, content):
    everything_on(on, afdian)
    with on.site.session() as db:
        db.execute(delete(pulse))
        db.commit()
    on.now[0] = EVE + 5 * HOUR
    tick(on)
    assert afdian.told == [] and "爱点灯" not in content.text


def test_afdian_down_for_long_is_not_a_backup(on, afdian):
    everything_on(on, afdian)
    afdian.reply = (500, {}, "")
    for _ in range(12):
        tick(on)
        on.now[0] += 600_000
    afdian.reply = None
    tick(on)
    assert len(afdian.told) == 1


def test_dropped_while_sending(on, owner, afdian, monkeypatch):
    from eavekit_sponsor.afdian import Afdian
    tell = Afdian.tell

    def dropped(self, *a):
        with on.site.session() as db:
            on.kit.plugins[0].book.cards.drop(db, 1)
            db.commit()
        tell(self, *a)

    monkeypatch.setattr(Afdian, "tell", dropped)
    afdian.orders = [order(amount="66.00")]
    tick(on)
    assert rows(on)[0]["state"] == "gone"


def test_odd_addresses(on):
    assert on.client(None).get("/sponsor/card/%00.png").status_code == 404


def test_every_start_begins_carefully(lab):
    from eavekit_sponsor.service import Book
    assert Book(lab.kit).met is False


@pytest.mark.parametrize("at,start", [("https://admin.example.com", "https://admin.example.com/sponsor/card/"), ("https://admin.example.com/", "https://admin.example.com/sponsor/card/"),
                                      ("https://www.example.com/card", "https://www.example.com/card/"), (" https://thanks.example.com/a/b/ ", "https://thanks.example.com/a/b/")])
def test_own_address(on, owner, afdian, at, start):
    """只写域名就用插件自己的路径；带着路径的照着用，由网关转过来。"""
    on.site.stored["sponsor_card_at"] = at
    afdian.orders = [order(amount="66.00")]
    tick(on)
    link = afdian.told[0]["content"].split("\n")[1]
    assert link == f"{start}{rows(on)[0]['key']}.png" == seen(owner)[0]["link"]


@pytest.mark.parametrize("at", ["http://x", "https://", "https:///card", "https://a.com/card?x=1", "https://a.com/#x", "https://a.com/ca rd", "https://me:pw@a.com"])
def test_bad_address(on, owner, at):
    on.site.stored["sponsor_card_at"] = at
    assert "感谢卡地址前缀" in owner.get("/admin/sponsor").json()["missing"]


def test_card_follows_tiers(on, afdian):
    """私信发的卡也按“谢礼档位”，没有单独的门槛；档位写错了先不查。"""
    tick(on)
    afdian.orders = [order("20261225010000", "名单：小甲", "4.99", user_id="a"), order("20261225020000", "名单：小乙", "5.00", user_id="b")]
    on.site.stored["sponsor_card_tiers"] = ["感谢卡"]
    tick(on)
    assert afdian.told == [] and rows(on) == []
    del on.site.stored["sponsor_card_tiers"]
    tick(on)
    assert [x["recipient"] for x in afdian.told] == ["b"]


def test_lower_tier_after_restart(on, afdian):
    """升级后门槛变低，以前没送过的只列出来等人看，不会一下子全发出去。"""
    on.site.stored["sponsor_card_tiers"] = ["66 感谢卡"]
    afdian.orders = [order("20261225010000", "名单：小乙", "5.00", user_id="b")]
    tick(on)
    del on.site.stored["sponsor_card_tiers"]
    on.kit.plugins[0].setup(on.kit)
    tick(on)
    assert afdian.told == [] and [x["state"] for x in rows(on)] == ["wait"]


def test_reasons_kept_in_the_table():
    """库里已经存着这两句，代码也拿它们比较。要改说法或翻译，只在显示的地方换。"""
    assert (made.ALONE, made.TWICE) == ("没有收到带谢礼页链接的自动回复，可以用订单号打开", "与另一位赞助者收到了相同的链接")
