import logging

import pytest
from conftest import LIST, order
from sqlalchemy import select, text, update

from eavekit_sponsor import people
from eavekit_sponsor.afdian import day_of, sign
from eavekit_sponsor.store import orders
from eavekit_sponsor.told import ASK, HIDE, NICK


def rows(lab):
    with lab.site.session() as db:
        return [dict(r._mapping) for r in db.execute(select(orders).order_by(orders.c.id))]


def tick(lab):
    with lab.site.session() as db:
        lab.kit.plugins[0].fetch(db)


@pytest.mark.parametrize("who,status", [(None, 401), ("", 403)])
def test_who_may(lab, who, status):
    c = lab.client(who)
    assert c.get("/admin/sponsor").status_code == status
    for path in ("fetch", "1/add", "1/skip", "1/down", "1/again", "card/try", "card/1/send", "card/1/done", "card/1/drop"):
        assert c.post(f"/admin/sponsor/{path}", json={"name": "x"}).status_code == status


def test_sign_like_the_guide():
    """拼法照官方文档：token、params、ts、user_id，中间没有别的字符。"""
    import hashlib
    assert sign("123", "abc", '{"a":333}', 1624339905) == hashlib.md5(b'123params{"a":333}ts1624339905user_idabc').hexdigest()


def test_day():
    assert day_of("202106232138371083454010626") == "2021-06-23"
    assert day_of("20219923213837108") == day_of("abc") == ""


def test_add_and_take_down(lab, owner, afdian, content):
    afdian.orders = [order(note="名单：小乙")]
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 1}
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 0}
    got = owner.get("/admin/sponsor").json()
    (one,) = got["waiting"]
    assert (one["name"], one["note"], one["day"], one["amount"], one["doubts"]) == ("小乙", "名单：小乙", "2026-12-25", "5.00", [])
    assert got["last"] and not got["missing"] and content.text == LIST
    assert owner.post(f"/admin/sponsor/{one['id']}/add", json={"name": " 小乙 "}).json() == {"ok": True}
    assert "  - { name: '小乙', date: 2026-12-25, amount: '5.00', way: 爱发电 }\n" in content.text
    assert owner.post(f"/admin/sponsor/{one['id']}/add", json={"name": "小乙"}).status_code == 409
    got = owner.get("/admin/sponsor").json()
    assert got["waiting"] == [] and got["added"][0]["on"] is True
    assert rows(lab)[0]["note"] is None  # 处理完留言就不留了
    assert owner.post(f"/admin/sponsor/{one['id']}/down").json() == {"ok": True}
    assert content.text == LIST and rows(lab)[0]["name"] is None
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 0}  # 撤下的不会又冒出来
    assert [a[1] for a in lab.site.audits] == ["sponsor.add", "sponsor.down"]


def test_removed_elsewhere(owner, afdian, content):
    afdian.orders = [order(note="名单：小乙")]
    owner.post("/admin/sponsor/fetch")
    owner.post("/admin/sponsor/1/add", json={"name": "小乙"})
    content.files["data/sponsor.yml"] = LIST.encode()
    assert owner.get("/admin/sponsor").json()["added"][0]["on"] is False
    assert owner.post("/admin/sponsor/1/down").status_code == 409


def test_skip(lab, owner, afdian, content):
    afdian.orders = [order(note="加油")]
    owner.post("/admin/sponsor/fetch")
    (one,) = owner.get("/admin/sponsor").json()["waiting"]
    assert one["name"] == ""  # 只是一句话，不当成名字
    assert owner.post(f"/admin/sponsor/{one['id']}/skip").json() == {"ok": True}
    assert content.text == LIST and rows(lab)[0]["note"] is None
    assert owner.get("/admin/sponsor").json()["waiting"] == []


def test_a_bad_name_never_goes_up(owner, afdian, content):
    afdian.orders = [order(note="名单：来 a.com")]
    owner.post("/admin/sponsor/fetch")
    assert owner.get("/admin/sponsor").json()["waiting"][0]["doubts"] == ["名称不能包含网址"]
    assert owner.post("/admin/sponsor/1/add", json={"name": "来 a.com"}).status_code == 422
    assert content.text == LIST


def test_only_new_sponsors_with_a_note(lab, owner, afdian):
    """起始那天以前的、没留言的、卖东西的、兑换码的、没付成的，都不收。"""
    afdian.orders = [order("20261224235959", "名单：老朋友"), order("20261225000000", "名单：新朋友"), order("20261225000001"),
                     order("20261225000002", "名单：买东西", product_type=1), order("20261225000003", "名单：兑换", "0.00"), order("20261225000004", "名单：没付", status=1)]
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 1}
    assert [x["name"] for x in owner.get("/admin/sponsor").json()["waiting"]] == ["新朋友"]


def test_does_not_turn_every_page(owner, afdian):
    afdian.orders = [order(f"202601{d:02}000000", "名单：老朋友") for d in range(1, 21)] + [order(f"20261225{h:02}0000", f"名单：{h}号") for h in range(5)]
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 5}
    assert len(afdian.asked) == 3


def test_nothing_private_is_kept(lab, owner, afdian, caplog):
    caplog.set_level(logging.DEBUG)
    afdian.orders = [order(note="名单：小乙")]
    owner.post("/admin/sponsor/fetch")
    with lab.site.session() as db:
        kept = repr(db.execute(text("SELECT * FROM sponsor_orders")).all())
    seen = kept + owner.get("/admin/sponsor").text + caplog.text
    for word in ("13800000000", "收件的人", "某某路", "secret-user", "secret-private", "202612251200001083454010626", "token-x"):
        assert word not in seen
    assert "小乙" not in kept
    assert all("token-x" not in raw for _, raw in afdian.asked)  # 令牌只拿来算签名


def test_auto(lab, owner, afdian, content):
    lab.site.stored["sponsor_auto"] = True
    afdian.orders = [order("20261225010000", "名单：小乙"), order("20261225020000", "加油"), order("20261225030000", "名单：官方客服"),
                     order("20261225040000", "名单：小乙", user_id="somebody"), order("20261225050000", "名单：小丙")]
    tick(lab)
    assert "'小乙'" in content.text and "'小丙'" in content.text and "官方" not in content.text and "加油" not in content.text
    assert content.text.count("小乙") == 1  # 同名的等人看
    assert [x["note"] for x in owner.get("/admin/sponsor").json()["waiting"]] == ["名单：小乙", "名单：官方客服", "加油"]


def test_auto_waits_for_a_day_it_can_read(lab, owner, afdian, content):
    lab.site.stored["sponsor_auto"] = True
    afdian.orders = [order("新写法", "名单：小乙")]
    tick(lab)
    assert content.text == LIST and owner.get("/admin/sponsor").json()["waiting"][0]["day"] == ""
    assert owner.post("/admin/sponsor/1/add", json={"name": "小乙"}).status_code == 200


def test_off_by_default(lab, afdian, content):
    afdian.orders = [order(note="名单：小乙")]
    with lab.site.session() as db:
        lab.kit.run_tasks(db)
    assert content.text == LIST and len(rows(lab)) == 1


@pytest.mark.parametrize("key,value,says", [("sponsor_token", "", "Token"), ("sponsor_since", "昨天", "2026-01-31"), ("sponsor_since", "2026-02-31", "2026-01-31"),
                                            ("sponsor_api", "http://x", "https")])
def test_not_ready(lab, owner, afdian, key, value, says):
    lab.site.stored[key] = value
    assert says in owner.get("/admin/sponsor").json()["missing"]
    assert owner.post("/admin/sponsor/fetch").status_code == 422
    tick(lab)
    assert afdian.asked == []


@pytest.mark.parametrize("reply,says", [
    ((302, {"Location": "http://127.0.0.1:1/"}, ""), "地址已变更"), ((500, {}, ""), "500"), ((200, {}, "<html>"), "无法识别"), ((200, {}, "[]"), "无法识别"),
    ((200, {}, '{"ec":200}'), "无法识别"), ((200, {}, '{"ec":200,"data":{"list":[1],"total_page":1}}'), "无法识别"), ((200, {}, '{"ec":400002}'), "时间"),
    ((200, {}, '{"ec":200,"data":{"list":[1],"total_page":1e999}}'), "无法识别"), ((200, {}, "[" * 99999), "无法识别"),
])
def test_afdian_acts_up(owner, afdian, reply, says):
    afdian.reply = reply
    got = owner.post("/admin/sponsor/fetch")
    assert got.status_code == 502 and says in got.json()["detail"]
    assert says in owner.get("/admin/sponsor").json()["error"]


def test_wrong_token_says_so_without_leaking(lab, owner, caplog):
    lab.site.stored["sponsor_token"] = "typo"
    got = owner.post("/admin/sponsor/fetch")
    assert "Token 错误" in got.json()["detail"] and "token-x" not in got.text + caplog.text


def test_tells_after_an_hour(lab, afdian):
    afdian.reply = (500, {}, "")
    book = lab.kit.plugins[0].book
    with lab.site.session() as db:
        for n in range(6):
            assert not book.troubles(db), n
            lab.kit.plugins[0].fetch(db)
        assert "500" in book.troubles(db)["sponsor afdian"]
        afdian.reply = None
        lab.kit.plugins[0].fetch(db)
        assert not book.troubles(db)


def test_list_not_readable(owner, afdian, content):
    afdian.orders = [order(note="名单：小乙")]
    owner.post("/admin/sponsor/fetch")
    content.files.clear()
    got = owner.get("/admin/sponsor").json()
    assert "没有 data/sponsor.yml" in got["list_error"] and len(got["waiting"]) == 1
    assert owner.post("/admin/sponsor/1/add", json={"name": "小乙"}).status_code == 422


def test_badge(lab, owner, afdian):
    afdian.orders = [order(note="名单：小乙")]
    owner.post("/admin/sponsor/fetch")

    class Me:
        def __init__(self, *perms):
            self.perms = perms

    with lab.site.session() as db:
        assert lab.kit.slot("menu.badge", db, Me("sponsor:manage")) == [("sponsor", 1)]
        assert lab.kit.slot("menu.badge", db, Me()) == [("sponsor", 0)]


# ---------- 留言留空怎么算 ----------
MORE = "留言包含其他内容，请确认对方是否愿意公开"
BLANK = "未填写名称，使用爱发电昵称"
HOUR = 3600_000


def names_up(content):
    return [x["name"] for x in people.people(content.text)][1:]


def waiting(owner):
    return [(x["note"], x["name"], x["doubts"]) for x in owner.get("/admin/sponsor").json()["waiting"]]


def test_blank_is_private_by_default(lab, owner, afdian, content):
    """留空就不公开：不收、不问昵称、哪里都看不到。说好了不公开的直接略过。"""
    lab.site.stored["sponsor_auto"] = True
    afdian.orders = [order("20261225010000"), order("20261225020000", "不公开"), order("20261225030000", "加油"), order("20261225040000", "名单：小乙")]
    tick(lab)
    assert names_up(content) == ["小乙"] and waiting(owner) == [("加油", "", [])]
    assert "爱点灯的人" not in owner.get("/admin/sponsor").text and not any(p.endswith("query-sponsor") for p, _ in afdian.asked)
    assert owner.get("/admin/sponsor").json()["told"].endswith("留空就不公开。")


def test_blank_uses_the_nick(lab, owner, afdian, content):
    lab.site.stored |= {"sponsor_auto": True, "sponsor_blank": NICK}
    afdian.nicks |= {"b": "阿灯", "c": "来 a.com", "d": "小瓦", "e": "安静的人"}
    afdian.orders = [order("20261225010000"), order("20261225020000", "加油", user_id="b"), order("20261225030000", user_id="c"),
                     order("20261225040000", "名单：瓦匠", user_id="d"),
                     order("20261225050000", "不公开", user_id="e"), order("20261225060000", "名单：不公开", user_id="e"), order("20261225070000", user_id="nobody")]
    tick(lab)
    assert names_up(content) == ["爱点灯的人", "瓦匠"]
    assert waiting(owner) == [("", "", []), ("", "来 a.com", ["名称不能包含网址"]), ("加油", "阿灯", [MORE])]
    assert all(x["nick"] is None for x in rows(lab) if x["state"] != "wait")
    assert [a[:2] for a in lab.site.audits] == [(None, "sponsor.auto")] * 2
    tick(lab)
    assert len(names_up(content)) == 2


def test_blank_waits_for_me(lab, owner, afdian, content):
    lab.site.stored |= {"sponsor_auto": True, "sponsor_blank": ASK}
    afdian.orders = [order()]
    tick(lab)
    assert content.text == LIST and waiting(owner) == [("", "爱点灯的人", [BLANK])]
    lab.site.stored["sponsor_blank"] = NICK  # 换之前收进来的，还是等人点
    lab.now[0] += HOUR // 6
    tick(lab)
    assert content.text == LIST and waiting(owner) == [("", "爱点灯的人", [BLANK])]


def test_new_rule_only_for_later_ones(lab, owner, afdian, content):
    """改设置之前赞助的，没看过新说明，照旧不公开。"""
    lab.site.stored["sponsor_auto"] = True
    afdian.orders = [order("20261225010000")]
    tick(lab)
    for _ in range(12):
        lab.now[0] += HOUR // 6
        tick(lab)
    lab.site.stored["sponsor_blank"] = NICK
    tick(lab)
    assert content.text == LIST and waiting(owner) == []
    afdian.nicks["b"] = "阿灯"
    afdian.orders.append(order("20261225030000", user_id="b"))
    tick(lab)
    assert names_up(content) == ["阿灯"]


def test_back_to_private(lab, owner, afdian, content):
    """换回不公开，收着的昵称马上不留。"""
    lab.site.stored["sponsor_blank"] = NICK
    afdian.orders = [order("20261225010000"), order("20261225020000", "加油")]
    tick(lab)
    lab.site.stored |= {"sponsor_blank": HIDE, "sponsor_auto": True}
    assert "爱点灯的人" not in owner.get("/admin/sponsor").text
    tick(lab)
    assert content.text == LIST and waiting(owner) == [("加油", "", [])] and all(x["nick"] is None for x in rows(lab))


def test_other_ways_to_say_no(lab, owner, afdian):
    lab.site.stored["sponsor_hide"] = "别放, 悄悄的"
    afdian.orders = [order("20261225010000", "悄悄的"), order("20261225020000", "名单：别放")]
    tick(lab)
    assert waiting(owner) == []


@pytest.mark.parametrize("blank,has", [(HIDE, "留空就不公开"), (ASK, "写“不公开”"), (NICK, "默认用你的爱发电昵称")])
def test_words_follow_the_rule(lab, owner, blank, has):
    lab.site.stored["sponsor_blank"] = blank
    assert has in owner.get("/admin/sponsor").json()["told"]


@pytest.mark.parametrize("note", ["不要公布", "不想让人知道", "别告诉别人", "不要提我", "无需公开", "please keep it private", "名单：小明\n别公布金额", "金额不公开", "加油", "🤫"])
def test_anything_else_said_waits(lab, owner, afdian, content, note):
    lab.site.stored |= {"sponsor_auto": True, "sponsor_blank": NICK}
    afdian.orders = [order(note=note)]
    tick(lab)
    assert content.text == LIST and owner.get("/admin/sponsor").json()["waiting"][0]["doubts"] == [MORE]


def test_the_same_person_again(lab, afdian, content):
    """每个月都赞助的人不用次次等人看，别人冒用他的名字还是要看。"""
    lab.site.stored |= {"sponsor_auto": True, "sponsor_blank": NICK}
    afdian.nicks["b"] = "爱点灯的人"
    afdian.orders = [order("20261225010000"), order("20270125010000"), order("20270125020000", user_id="b")]
    tick(lab)
    assert names_up(content) == ["爱点灯的人"] * 2


def test_one_broken_note_does_not_stop_the_rest(lab, owner, afdian, content):
    afdian.orders = [order("20261225010000", "名单：小乙"), order("20261225020000", "名单：小丙")]
    owner.post("/admin/sponsor/fetch")
    with lab.site.session() as db:
        db.execute(update(orders).where(orders.c.id == 1).values(note="坏的"))
        db.commit()
    lab.site.stored["sponsor_auto"] = True
    tick(lab)
    assert names_up(content) == ["小丙"]
    assert owner.get("/admin/sponsor").json()["waiting"][0]["doubts"] == ["留言无法解密"]


def test_half_a_character(owner, afdian):
    afdian.orders = [order(note="名单：小\ud800乙")]
    assert owner.post("/admin/sponsor/fetch").json() == {"fresh": 1}


def test_without_the_amount(lab, owner, afdian, content):
    afdian.orders = [order(note="名单：小乙，金额不公开")]
    owner.post("/admin/sponsor/fetch")
    owner.post("/admin/sponsor/1/add", json={"name": "小乙", "amount": False})
    assert "  - { name: '小乙', date: 2026-12-25, way: 爱发电 }\n" in content.text and rows(lab)[0]["amount"] == ""
    assert owner.get("/admin/sponsor").json()["added"][0]["on"] is True
    assert owner.post("/admin/sponsor/1/again").status_code == 409
    content.files["data/sponsor.yml"] = LIST.encode()  # 在发布队列里感谢卡已撤销
    assert owner.post("/admin/sponsor/1/again").json() == {"ok": True}
    assert names_up(content) == ["小乙"]
    assert owner.post("/admin/sponsor/1/down").json() == {"ok": True} and content.text == LIST


@pytest.mark.parametrize("before", [HIDE, ASK])
def test_changed_while_asking(lab, owner, afdian, content, monkeypatch, before):
    """查到一半改了设置：这一次还照开头的算，改之前来的不会用昵称放上去。"""
    lab.site.stored |= {"sponsor_auto": True, "sponsor_blank": before}
    book = lab.kit.plugins[0].book
    tick(lab)
    lab.now[0] += HOUR // 6
    afdian.orders, fetch = [order("20261225000700")], book.fetch

    def slow():
        got = fetch()
        lab.site.stored["sponsor_blank"] = NICK
        return got

    monkeypatch.setattr(book, "fetch", slow)
    tick(lab)
    monkeypatch.setattr(book, "fetch", fetch)
    for _ in range(3):
        lab.now[0] += HOUR // 6
        tick(lab)
    assert content.text == LIST


def test_private_words_still_wait_when_taken_off(lab, owner, afdian, content):
    lab.site.stored |= {"sponsor_auto": True, "sponsor_hide": ""}
    said = ["名单：保密", "名单：无", "名单：算了", "昵称：没有", "名单：no", "名单：不公开"]
    afdian.orders = [order(f"202612250{n}0000", x) for n, x in enumerate(said)]
    tick(lab)
    assert content.text == LIST and all("可能不希望加入名单" in d for _, _, d in waiting(owner)) and len(waiting(owner)) == 6
