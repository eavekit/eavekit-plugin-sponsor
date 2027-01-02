"""用爱发电方案的自动随机回复送谢礼页的链接。"""
import pytest
from conftest import EVE, PLAN, order
from sqlalchemy import delete, select

from eavekit_sponsor.afdian import Afdian, Trouble
from eavekit_sponsor.links import KEY, plan_of
from eavekit_sponsor.store import cards, links

HOUR = 3600_000
BAD = (200, {}, '{"ec":400001,"em":"params incomplete"}')
AT = "https://thanks.example.com/card/"
FILL = "/admin/sponsor/links/fill"
THIS = {"plan": PLAN}


def tick(lab):
    with lab.site.session() as db:
        lab.kit.plugins[0].fetch(db)


def buy(afdian, at="20261225010000", link="", **more):
    """买了方案，平台发了一条。"""
    x = order(at, plan_id=PLAN, **{"amount": "66.00", "note": "名单：小明", **more})
    afdian.orders.append(x)
    if link:
        afdian.sent[x["out_trade_no"]] = link


def rows(lab, table=cards):
    with lab.site.session() as db:
        return [dict(r._mapping) for r in db.execute(select(table))]


def said(lab):
    with lab.site.session() as db:
        return lab.kit.plugins[0].book.troubles(db)


def get(lab, link):
    return lab.client(None).get(f"/sponsor/card/{KEY.findall(link)[0]}")


def wrote(afdian):
    return [p for p, _ in afdian.asked if p.endswith("update-plan-reply")]


def left(owner):
    return owner.get("/admin/sponsor").json()["plans"][0]["left"]


@pytest.fixture
def on(lab):
    lab.site.stored |= {"sponsor_card_at": "https://thanks.example.com/card", "sponsor_card_plan": [f"https://afdian.com/order/create?plan_id={PLAN}&product_type=0"]}
    lab.now[0] = EVE + 5 * HOUR
    return lab


@pytest.fixture
def made(on, owner):
    return owner.post("/admin/sponsor/links", json=THIS).json()["links"]


def test_plan_of():
    assert plan_of(PLAN) == plan_of(f" https://afdian.com/order/create?plan_id={PLAN}&x=1 ") == PLAN
    assert plan_of("修一段屋檐") == plan_of("https://afdian.com/a/x") == plan_of("") == ""


def test_plans_are_ids(on, owner):
    """只填 ID、以前的整条链接都能读，重复的算一个，认不出的单独列出。"""
    other = "cd" * 16
    on.site.stored["sponsor_card_plan"] = f"https://afdian.com/order/create?plan_id={PLAN}&product_type=0,{other},{PLAN},写错的,写错的"
    got = owner.get("/admin/sponsor").json()
    assert [x["id"] for x in got["plans"]] == [PLAN, other] and got["plan_wrong"] == ["写错的"] and "32 位方案 ID" in got["missing"]
    assert owner.post(FILL, json=THIS).status_code == 422
    on.site.stored["sponsor_card_plan"] = f"{PLAN},{other}"
    got = owner.get("/admin/sponsor").json()
    assert got["plan_wrong"] == [] and not got["missing"] and owner.post(FILL, json=THIS).json()["done"]


# ---------- 放进方案 ----------
def test_fill_only_adds(on, owner, afdian):
    assert owner.post(FILL, json=THIS).json() == {"done": True, "left": 20}
    lines = afdian.plan["replay_random_content"].split("\n")
    assert lines[:2] == ["旧码一", "旧码二"] and len(set(lines)) == 22 and all(x.startswith(AT) for x in lines[2:])
    assert afdian.plan["reply_content"] == "谢谢！" and left(owner) == 20
    (got,) = owner.post("/admin/sponsor/links/check").json()
    assert (got["name"], got["left"], got["others"], got["used"], got["twice"]) == ("修一段屋檐", 20, 2, 0, 0)


def test_fill_needs_the_owner_in_person(on, owner, afdian):
    on.site.verified = False
    assert owner.post(FILL, json=THIS).status_code == 428
    assert [on.client(who).post(FILL, json=THIS).status_code for who in (None, "")] == [401, 403] and afdian.asked == []
    on.site.verified = True
    assert owner.post(FILL, json={"plan": "cd" * 16}).status_code == 422


@pytest.mark.parametrize("reply", [BAD, (500, {}, ""), (200, {}, '{"ec":200,"data":{}}'),
                                   (200, {}, f'{{"ec":200,"data":{{"plan":{{"plan_id":"{PLAN}","name":"x","reply_content":""}}}}}}')])
def test_unreadable_plan_is_never_written(on, owner, afdian, reply):
    """读不出现有的随机回复就不写，不能当成空的。"""
    afdian.wrong["query-plan"] = reply
    assert owner.post(FILL, json=THIS).status_code == 502 and owner.post("/admin/sponsor/links/check").status_code == 502
    assert wrote(afdian) == [] and rows(on, links) == []


def test_refused_or_ignored(on, owner, afdian):
    afdian.wrong["update-plan-reply"] = BAD
    got = owner.post(FILL, json=THIS)
    assert got.status_code == 502 and "没有更改" in got.json()["detail"] and rows(on, links) == []
    afdian.wrong["update-plan-reply"] = (200, {}, '{"ec":200,"data":{}}')  # 说好了却没写进去
    assert owner.post(FILL, json=THIS).json() == {"done": False, "left": 0}
    assert "手动粘贴" in owner.get("/admin/sponsor").json()["halt"]["why"]


def test_unsure_reads_again(on, owner, afdian, monkeypatch):
    """写的时候断了：再读一遍，真写进去了就算成，读不到就说不确定。"""
    real = Afdian.append

    def cut(self, plan, lines):
        real(self, plan, lines)
        raise Trouble("连不上爱发电")
    monkeypatch.setattr(Afdian, "append", cut)
    assert owner.post(FILL, json=THIS).json()["done"] is True

    def gone(self, plan, lines):
        afdian.wrong["query-plan"] = (500, {}, "")
        cut(self, plan, lines)
    monkeypatch.setattr(Afdian, "append", gone)
    assert owner.post(FILL, json=THIS).json()["done"] is False
    halt = owner.get("/admin/sponsor").json()["halt"]
    assert "不要重复补充" in halt["why"] and halt["before"].startswith("旧码一")
    afdian.wrong.clear()
    owner.post("/admin/sponsor/check")  # 只是测试连接，不算核对过
    assert owner.get("/admin/sponsor").json()["halt"]["why"]
    owner.post("/admin/sponsor/links/check")  # 站长核对过了
    assert owner.get("/admin/sponsor").json()["halt"] == {"why": "", "before": ""}


def test_says_when_the_old_ones_are_gone(on, owner, afdian, monkeypatch):
    """平台没照“追加”办，把原来的给站长看，好粘回去；自动补充也停下。"""
    monkeypatch.setattr(Afdian, "append", lambda self, plan, lines: afdian.plan.update(replay_random_content="\n".join(lines[:3])))
    on.site.stored["sponsor_card_fill"] = True
    tick(on)
    halt = owner.get("/admin/sponsor").json()["halt"]
    assert "不符" in halt["why"] and halt["before"] == "旧码一\n旧码二" and "旧码一" not in str(rows(on, links)) and "sponsor fill" in said(on)
    many = len(afdian.asked)
    tick(on)
    assert not [p for p, _ in afdian.asked[many:] if p.endswith("query-plan")]


def test_auto_fill_is_off_until_switched_on(on, owner, afdian):
    tick(on)
    assert wrote(afdian) == [] and "sponsor links" in said(on)
    on.site.stored["sponsor_card_fill"] = True
    for _ in range(3):
        tick(on)
    assert len(wrote(afdian)) == 1 and left(owner) == 20 and said(on) == {}


def test_paste_by_hand(on, owner, afdian, made):
    assert len(set(made)) == 20
    afdian.plan["replay_random_content"] = "\n".join(made[:3] + made[:1])
    (got,) = owner.post("/admin/sponsor/links/check").json()
    assert (got["left"], got["others"], got["twice"]) == (3, 0, 1)
    assert [owner.post("/admin/sponsor/links", json=THIS).status_code for _ in range(10)] == [200] * 9 + [409] and wrote(afdian) == []


@pytest.mark.parametrize("key,value", [("sponsor_card_plan", []), ("sponsor_card_plan", ["修屋檐"]), ("sponsor_card_at", ""), ("sponsor_token", "")])
def test_not_ready(on, owner, afdian, key, value):
    on.site.stored[key] = value
    assert {owner.post("/admin/sponsor/links", json=THIS).status_code, owner.post(FILL, json=THIS).status_code, owner.post("/admin/sponsor/links/check").status_code} == {422}
    assert afdian.asked == []


# ---------- 对上订单 ----------
def test_same_link_gets_the_name(on, owner, afdian, made):
    got = get(on, made[0])
    assert "正在准备" in got.text and got.headers["cache-control"] == "no-store"
    buy(afdian, link=f"谢礼：{made[0]}")
    tick(on)
    assert 'alt="小明"' in get(on, made[0]).text
    (one,) = rows(on)
    assert one["state"] == "sent" and one["who"] is None and afdian.told == [] and "secret-user" not in str(one)
    assert left(owner) == 19 and "正在准备" in get(on, made[1]).text
    tick(on)
    assert len(rows(on)) == 1


def test_opening_right_after_paying(on, afdian, made):
    """付款就打开，不用等下一次定时查；还没有结果时不会每次打开都去问。"""
    get(on, made[1])
    many = len(afdian.asked)
    buy(afdian, link=made[0])
    assert "正在准备" in get(on, made[0]).text and len(afdian.asked) == many
    on.kit.plugins[0].book.gifts.asked = 0.0
    assert 'alt="小明"' in get(on, made[0]).text


def test_two_people_never_share(on, owner, afdian, made):
    """平台把同一条发给两个人：先来的不变，后一位的留给站长，或者自己用订单号打开。"""
    buy(afdian, "20261225010000", made[0])
    tick(on)
    buy(afdian, "20261225020000", made[0], user_id="b", note="名单：小乙")
    tick(on)
    assert 'alt="小明"' in get(on, made[0]).text and "小乙" not in get(on, made[0]).text
    two = next(x for x in owner.get("/admin/sponsor").json()["cards"] if x["name"] == "小乙")
    assert two["state"] == "hand" and "相同的链接" in two["why"] and made[0] not in two["words"] and two["link"] in two["words"]
    assert on.client(None).post("/sponsor/card/find", data=None, content=f"number={afdian.orders[-1]['out_trade_no']}", follow_redirects=False).status_code == 303
    assert {x["state"] for x in rows(on)} == {"sent"} and afdian.told == []


def test_waits_for_the_platform(on, afdian, made):
    """刚付款还查不到，先等等；一直没有的，对方能用订单号打开。"""
    buy(afdian, "20261225045000")
    tick(on)
    assert rows(on) == []
    on.now[0] += HOUR
    tick(on)
    assert rows(on)[0]["state"] == "sent" and "订单号" in rows(on)[0]["why"] and afdian.told == []


def test_broken_reply_does_not_stop_the_list(on, owner, afdian, made):
    """查不成时名单照常，谢礼页先不动，免得另做一页；查成了再写名字。"""
    afdian.wrong["query-random-reply"] = BAD
    buy(afdian, link=made[0])
    tick(on)
    got = owner.get("/admin/sponsor").json()
    assert got["waiting"][0]["name"] == "小明" and got["error"] == "" and "400001" in got["reply_error"] and rows(on) == []
    assert "400001" in said(on)["sponsor replies"]
    afdian.wrong.clear()
    tick(on)
    assert 'alt="小明"' in get(on, made[0]).text and said(on) == {}


def test_odd_name_waits(on, owner, afdian, made):
    buy(afdian, link=made[0], note="名单：官方客服")
    tick(on)
    (one,) = owner.get("/admin/sponsor").json()["cards"]
    assert one["state"] == "wait" and "官方" not in get(on, made[0]).text and "路过的人" in get(on, made[0]).text
    assert owner.post(f"/admin/sponsor/card/{one['id']}/send", json={"name": "小瓦"}).status_code == 200
    assert 'alt="小瓦"' in get(on, made[0]).text and rows(on)[0]["state"] == "sent"
    owner.post(f"/admin/sponsor/card/{one['id']}/drop")
    assert get(on, made[0]).status_code == 404


def test_only_those_plans(on, afdian, made):
    """别的方案不收；写了昵称也不用，只用留言里的名字。"""
    afdian.orders = [order("20261225010000", amount="66.00")]
    buy(afdian, "20261225020000", made[0], note="")
    tick(on)
    assert len(rows(on)) == 1 and "爱点灯的人" not in get(on, made[0]).text and "路过的人" in get(on, made[0]).text


def test_survives_an_old_backup(on, afdian, made):
    """退回旧备份，后来放进方案的链接表里没有了，照样认得，名字也写得上。"""
    with on.site.session() as db:
        db.execute(delete(links))
        db.commit()
    assert "正在准备" in get(on, made[0]).text
    buy(afdian, link=made[0])
    tick(on)
    assert 'alt="小明"' in get(on, made[0]).text
    assert get(on, "/" + "A" * 22).status_code == 404


def test_switching_stops_messages(on, afdian, made):
    """以前排着要发私信的，换成谢礼页以后不再发。"""
    plan = on.site.stored["sponsor_card_plan"]
    on.site.stored |= {"sponsor_card": "2026-12-25", "sponsor_card_plan": []}
    afdian.orders = [order("20261225010000", amount="66.00"), order("20261225020000", amount="66.00")]
    tick(on)
    before = len(afdian.told)
    with on.site.session() as db:
        db.execute(cards.update().values(state="ready"))
        db.commit()
    on.site.stored["sponsor_card_plan"] = plan
    tick(on)
    assert len(afdian.told) == before and {x["state"] for x in rows(on)} == {"hand"} and not any(x["who"] for x in rows(on))


def test_check_reads_the_plan(on, owner, afdian, monkeypatch):
    monkeypatch.setattr("eavekit_sponsor.checks.reach", lambda link: "")
    got = owner.post("/admin/sponsor/check").json()
    assert got["items"][-1] == {"name": "谢礼页方案", "ok": True, "why": ""} and "路过的人" in get(on, got["link"]).text
    afdian.wrong["query-plan"] = BAD
    assert owner.post("/admin/sponsor/check").json()["items"][-1]["ok"] is False and wrote(afdian) == []


def test_sold_while_filling(on, owner, afdian, monkeypatch):
    """补充的那几秒里正好卖掉一条，不算出错；真出错时，给人粘回去的内容里没有我们的链接。"""
    owner.post(FILL, json=THIS)
    real = Afdian.append

    def sold(self, plan, lines):
        real(self, plan, lines)
        afdian.plan["replay_random_content"] = "\n".join(x for x in afdian.plan["replay_random_content"].split("\n") if x != one)
    monkeypatch.setattr(Afdian, "append", sold)
    one = afdian.plan["replay_random_content"].split("\n")[2]
    assert owner.post(FILL, json=THIS).json() == {"done": True, "left": 39} and owner.get("/admin/sponsor").json()["halt"]["why"] == ""
    one = "旧码一"
    assert owner.post(FILL, json=THIS).json()["done"] is False
    assert owner.get("/admin/sponsor").json()["halt"]["before"] == "旧码一\n旧码二"


def test_stops_after_refusals(on, owner, afdian):
    """一直被拒绝就停下提醒，核对过再接着来。"""
    on.site.stored["sponsor_card_fill"] = True
    afdian.wrong["update-plan-reply"] = BAD
    for _ in range(6):
        tick(on)
    assert len(wrote(afdian)) == 3 and "400001" in owner.get("/admin/sponsor").json()["halt"]["why"] and "sponsor fill" in said(on)
    afdian.wrong.clear()
    owner.post("/admin/sponsor/links/check")
    tick(on)
    assert left(owner) == 20 and said(on) == {}


def test_in_english(on, afdian):
    """存的是中文，英文的人看到英文。告警、卡没发成的原因、方案没补成的原因、测试连接和谢礼页都一样。"""
    on.site.languages = ("zh-CN", "en")
    zh, en = on.client("sponsor:manage"), on.client("sponsor:manage", **{"Accept-Language": "en"})
    links = en.post("/admin/sponsor/links", json=THIS).json()["links"]
    buy(afdian, link=links[0], note="名单：微信小明")
    buy(afdian, "20261225020000", link="", note="")
    tick(on)
    got, same = en.get("/admin/sponsor").json(), zh.get("/admin/sponsor").json()
    assert got["waiting"][0]["doubts"][0] == "May be contact information" and same["waiting"][0]["doubts"][0] == "可能是联系方式"
    assert got["tiers"] == ["¥5: Thank-you card", "¥15: Name wallpaper", "¥88: Lantern"] and got["blank"] == "Keep private"
    assert "No automatic reply" in str(got["cards"]) and "没有收到" in str(same["cards"])
    afdian.wrong["update-plan-reply"] = BAD
    for _ in range(3):
        last = en.post(FILL, json=THIS)
    assert last.json()["detail"].startswith("Couldn't add links. The plan wasn't changed: Afdian says the request is incomplete (code 400001). Afdian says: params")
    assert en.get("/admin/sponsor").json()["halt"]["why"].startswith("Afdian refused to add links 3 times in a row")
    assert zh.get("/admin/sponsor").json()["halt"]["why"].startswith("爱发电连续 3 次拒绝追加")
    assert said(on)["sponsor fill"].to("en").startswith("Couldn't add thank-you page links")
    assert "Afdian API" in [x["name"] for x in en.post("/admin/sponsor/check").json()["items"]]
    where = f"/sponsor/card/{KEY.findall(links[0])[0]}"
    page = on.client(None, **{"Accept-Language": "en"}).get(where).text
    assert '<html lang="en">' in page and "A kind passerby" in page and "Save thank-you card" in page and "谢谢你，" not in page
    assert '<html lang="zh-CN">' in on.client(None).get(where).text
    assert "find this order. Check the order number" in on.client(None, **{"Accept-Language": "en"}).post("/sponsor/card/find", content="number=1").text


def test_private_message_failure_in_english(lab, afdian):
    """私信没发成的原因存了两种语言，再看时照看的人的语言给。"""
    lab.site.languages = ("zh-CN", "en")
    lab.site.stored |= {"sponsor_card": "2026-12-25", "sponsor_card_at": "https://admin.example.com/"}
    en, afdian.telling = lab.client("sponsor:manage", **{"Accept-Language": "en"}), (404, {}, "")
    assert en.post("/admin/sponsor/card/try").json()["detail"] == "Couldn't send: Afdian returned error 404"
    assert en.get("/admin/sponsor").json()["cards"][0]["why"] == "Afdian returned error 404"
    assert lab.client("sponsor:manage").get("/admin/sponsor").json()["cards"][0]["why"] == "爱发电返回错误 404"
