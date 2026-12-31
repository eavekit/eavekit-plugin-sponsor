"""谢礼页给谁看到什么。"""
import io
import re
import zipfile
from base64 import b64encode
from datetime import datetime, timedelta, timezone

import pytest
from conftest import order
from test_links import AT, buy, get, made, on, rows, tick  # noqa: F401  两个夹具也从那边来

PNG = b"\x89PNG\r\n\x1a\n"
FIND = "/sponsor/card/find"


def put(owner, title, least=5, month="", name="图.png", body=PNG + b"1", ratio=50):
    return owner.post("/admin/sponsor/gifts", json={"title": title, "least": least, "month": month, "name": name, "ratio": ratio, "data": b64encode(body).decode()})


def today(lab, day):
    lab.site.clock = datetime.fromisoformat(f"{day}T12:00:00").replace(tzinfo=timezone(timedelta(hours=8)))


def seek(lab, number):
    return lab.client(None).post(FIND, content=f"number={number}", follow_redirects=False)


@pytest.fixture
def walls(on, owner):  # noqa: F811
    today(on, "2026-12-25")
    for title, least, month in (("路灯壁纸", 5, ""), ("四时壁纸", 15, ""), ("一月壁纸", 15, "2027-01"), ("十二月壁纸", 5, "2026-12")):
        assert put(owner, title, least, month).status_code == 200


def test_tiers(on, owner, afdian, made, walls):  # noqa: F811
    """按每月多少给，写着名字的卡和壁纸按“谢礼档位”。"""
    buy(afdian, "20261225010000", made[0], amount="5.00", user_id="a")
    buy(afdian, "20261225010100", made[1], amount="66.00", user_id="b")
    buy(afdian, "20261225010200", made[2], amount="60.00", month=12, user_id="c")
    tick(on)
    low, high, long = (get(on, x).text for x in made[:3])
    assert "路灯壁纸" in low and "十二月壁纸" in low and "四时壁纸" not in low and "card.png" in low and "phone.png" not in low
    assert "四时壁纸" in high and "card.png" in high and "phone.png" in high and "一月壁纸" not in high and "year.png" not in high
    assert "路灯壁纸" in long and "四时壁纸" not in long and "card.png" in long and "phone.png" not in long
    assert not re.search(r"66|60\.00|5\.00", re.sub(r'data:[^"]+|<style>.*</style>|/sponsor[^"]+|' + "|".join(x.rsplit("/", 1)[1] for x in made[:3]), "", low + high + long))


def test_files(on, owner, afdian, made, walls):  # noqa: F811
    """看不到的，猜地址也拿不到。"""
    put(owner, "路灯壁纸", name="图.png", body=PNG + b"22")
    ids = {x["title"]: x["id"] for x in owner.get("/admin/sponsor").json()["gifts"]}
    buy(afdian, link=made[0], amount="5.00")
    tick(on)
    at, who = f"/sponsor/card/{made[0].rsplit('/', 1)[1]}", on.client(None)
    got = who.get(f"{at}/{ids['路灯壁纸']}.zip")
    assert sorted(zipfile.ZipFile(io.BytesIO(got.content)).read(x) for x in zipfile.ZipFile(io.BytesIO(got.content)).namelist()) == [PNG + b"1", PNG + b"22"]
    got = who.get(f"{at}/{ids['路灯壁纸']}.png")
    assert got.content == PNG + b"1" and got.headers["content-type"] == "image/png" and got.headers["x-robots-tag"] == "noindex"
    for x in (f"{ids['四时壁纸']}.png", f"{ids['四时壁纸']}.zip", f"{ids['一月壁纸']}.png", "year.png", "phone.png", "999.png", "x"):
        assert who.get(f"{at}/{x}").status_code == 404
    assert who.get(f"{AT[25:]}{made[1].rsplit('/', 1)[1]}/{ids['路灯壁纸']}.png").status_code == 404


def test_same_person_same_page(on, afdian, made, walls):  # noqa: F811
    """续费的，新旧链接是同一页，多出当月的；满一年多一张周年卡。"""
    buy(afdian, "20261225010000", made[0], amount="15.00", note="")
    buy(afdian, "20270124010000", made[1], amount="66.00")
    today(on, "2027-01-24")
    tick(on)
    a, b = (re.sub(r"[\w-]{22}/", "", get(on, x).text) for x in made[:2])
    assert a == b and "第 2 个月" in a and 'alt="小明"' in a and "一月壁纸" in a and "往月" in a and "十二月壁纸" in a and "year.png" not in a
    assert len({x["person"] for x in rows(on)}) == 1
    buy(afdian, "20270224010000", made[2], amount="792.00", month=12)
    today(on, "2027-12-01")
    tick(on)
    assert "第 13 个月" in get(on, made[0]).text and "year.png" in get(on, made[0]).text
    got = on.client(None).get(f"/sponsor/card/{made[0].rsplit('/', 1)[1]}/year.png")
    assert got.content.startswith(PNG)


def test_twelve_months_at_once(on, afdian, made):  # noqa: F811
    """一次付一年的，也是一个月一个月地算。"""
    buy(afdian, link=made[0], amount="792.00", month=12)
    today(on, "2026-12-25")
    tick(on)
    assert "year.png" not in get(on, made[0]).text and "个月" not in get(on, made[0]).text
    today(on, "2027-11-25")
    assert "第 12 个月" in get(on, made[0]).text and "year.png" in get(on, made[0]).text


# ---------- 用订单号打开 ----------
def test_by_number(on, afdian):  # noqa: F811
    """自选金额的、比起始日期早的，都能自己打开，打开几次都是同一页。"""
    afdian.orders = [order("20240102030405", "名单：老朋友", "66.00", plan_id="")]
    number = afdian.orders[0]["out_trade_no"]
    one, two = seek(on, number), seek(on, f"%20{number}+")
    assert one.status_code == two.status_code == 303 and one.headers["location"] == two.headers["location"]
    assert 'alt="老朋友"' in get(on, "/" + one.headers["location"]).text and len(rows(on)) == 1 and number not in str(rows(on))
    assert on.client(None).get(FIND).status_code == 200


def test_number_cannot_be_guessed(on, afdian):  # noqa: F811
    """错的说法都一样；试多了就停，停了以后对的也不给。"""
    buy(afdian)
    real = afdian.orders[0]["out_trade_no"]
    wrong = ["", "1", "x" * 30, real[:-1] + "9", real + "0", "99999999999999" + real[14:], "<script>"]
    got = [seek(on, x) for x in wrong]
    assert {x.status_code for x in got} == {404} and len({x.text for x in got}) == 1 and "script" not in got[-1].text
    assert seek(on, real).status_code == 303
    got = seek(on, real)
    assert got.status_code == 429 and "location" not in got.headers


def test_number_not_paid_or_dropped(on, owner, afdian):  # noqa: F811
    buy(afdian, status=1)
    assert seek(on, afdian.orders[0]["out_trade_no"]).status_code == 404 and rows(on) == []
    afdian.orders[0]["status"] = 2
    assert seek(on, afdian.orders[0]["out_trade_no"]).status_code == 303
    owner.post(f"/admin/sponsor/card/{rows(on)[0]['id']}/drop")
    assert seek(on, afdian.orders[0]["out_trade_no"]).status_code == 404
    afdian.reply = (500, {}, "")
    assert seek(on, afdian.orders[0]["out_trade_no"][:-1] + "9").status_code == 503


def test_off_without_plans(lab, owner):
    assert lab.client(None).get(FIND).status_code == 404 and seek(lab, "20240102030405" + "1" * 13).status_code == 404


# ---------- 站长放图 ----------
def test_put_and_delete(on, owner):  # noqa: F811
    assert put(owner, "表情", name="../a b.PNG").status_code == 200 and put(owner, "表情", body=b"GIF89a").status_code == 200
    (one,) = owner.get("/admin/sponsor").json()["gifts"]
    assert one["files"] == 2 and one["title"] == "表情"
    assert [put(owner, "坏", body=x).status_code for x in (b"<svg>", b"", b"RIFF1234WAVE")] == [422] * 3
    assert put(owner, " ").status_code == put(owner, "坏", month="2027-13").status_code == 422 and put(owner, "大", body=PNG + b"0" * (3 << 20)).status_code in (413, 422)
    assert on.client("").post("/admin/sponsor/gifts", json={}).status_code == 403
    assert owner.post(f"/admin/sponsor/gifts/{one['id']}/delete").status_code == 200 and owner.get("/admin/sponsor").json()["gifts"] == []
    assert owner.post(f"/admin/sponsor/gifts/{one['id']}/delete").status_code == 404


def test_page_is_locked_down(on, owner, afdian, made):  # noqa: F811
    """名字、标题、留言都当文字写，页面不带脚本。"""
    on.site.stored["sponsor_card_page"] = "<img src=x>"
    put(owner, "<b>表情𠮷</b>", name='"><script>.png')
    buy(afdian, link=made[0])
    tick(on)
    got = get(on, made[0])
    assert "<img src=x>" not in got.text and "<script" not in got.text and "<b>" not in got.text and "&lt;img" in got.text
    assert "script" not in got.headers["content-security-policy"] and got.headers["x-robots-tag"] == "noindex" and got.headers["referrer-policy"] == "no-referrer"


def test_lantern(on, owner, content, afdian):  # noqa: F811
    """够数的在名单里带上灯笼，按月均算；不显示金额的不带。撤下和重新加都照旧。"""
    buy(afdian, "20261225010000", amount="1056.00", month=12, remark="名单：一年")
    buy(afdian, "20261225010100", amount="88.00", month=3, remark="名单：三月")
    buy(afdian, "20261225010200", amount="88.00", remark="名单：藏着")
    tick(on)
    ids = {x["name"]: x["id"] for x in owner.get("/admin/sponsor").json()["waiting"]}
    for name, oid in ids.items():
        assert owner.post(f"/admin/sponsor/{oid}/add", json={"name": name, "amount": name != "藏着"}).status_code == 200
    lit = [x for x in content.text.splitlines() if "lantern: true" in x]
    assert len(lit) == 1 and "一年" in lit[0]
    content.files["data/sponsor.yml"] = content.text.replace(", lantern: true", ", lantern: false").encode()
    assert owner.post(f"/admin/sponsor/{ids['一年']}/down").status_code == 200 and "一年" not in content.text


def test_tiers_are_yours(on, owner, afdian, made):  # noqa: F811
    """档位和内容自己写。要寄的只在付过的月份里写着，写错了不查。"""
    on.site.stored["sponsor_card_tiers"] = ["10 感谢卡", "20元 名字壁纸", "39 每年一次<b>明信片</b>"]
    buy(afdian, "20261225010000", made[0], amount="9.00", user_id="a")
    buy(afdian, "20261225010100", made[1], amount="39.00", user_id="b")
    today(on, "2026-12-26")
    tick(on)
    low, high = (get(on, x).text for x in made[:2])
    assert "card.png" not in low and "明信片" not in low and "收货地址" not in low
    assert "card.png" in high and "phone.png" in high and "每年一次&lt;b&gt;明信片" in high and "请在爱发电填写收货地址" in high
    today(on, "2027-03-01")
    assert "明信片" not in get(on, made[1]).text and "card.png" in get(on, made[1]).text
    for bad in (["感谢卡"], ["5"], ["88"], ["-5 感谢卡"], ["５ 感谢卡"], ["8.8 书签"], ["1000000 书签"], ["5 感谢卡、15 名字壁纸"], ["5感谢卡"]):
        on.site.stored["sponsor_card_tiers"] = bad
        assert "谢礼档位" in owner.get("/admin/sponsor").json()["missing"]
    on.site.stored["sponsor_card_tiers"] = []
    assert owner.get("/admin/sponsor").json()["missing"] == "" and "card.png" not in get(on, made[1]).text


# ---------- 先用订单号打开的 ----------
def test_number_uses_the_platform_link(on, afdian, made):  # noqa: F811
    """平台已经发过链接的，用订单号打开也是那一页。"""
    buy(afdian, link=made[0])
    assert seek(on, afdian.orders[0]["out_trade_no"]).headers["location"].endswith(made[0].rsplit("/", 1)[1])
    assert 'alt="小明"' in get(on, made[0]).text and len(rows(on)) == 1


def test_both_links_open_the_same_page(on, owner, afdian, made, walls):  # noqa: F811
    """先开了新页，后来才知道平台发的是哪条：两条都能打开，图也拿得到。撤掉了就都打不开。"""
    buy(afdian)
    number = afdian.orders[0]["out_trade_no"]
    mine = seek(on, number).headers["location"]
    afdian.sent[number] = made[0]
    assert 'alt="小明"' in get(on, made[0]).text and 'alt="小明"' in get(on, "/" + mine).text  # 点开的那一刻就对上
    assert on.client(None).get(f"/sponsor/card/{made[0].rsplit('/', 1)[1]}/card.png").status_code == 200
    many = len(afdian.asked)
    tick(on)
    assert len(rows(on)) == 1 and not [p for p, _ in afdian.asked[many:] if p.endswith("query-random-reply")]
    assert owner.get("/admin/sponsor").json()["plans"][0]["left"] == 19
    buy(afdian, "20261225030000", made[0], user_id="b", note="名单：小乙")  # 平台又把它发给别人
    tick(on)
    assert "小乙" not in get(on, made[0]).text and len(rows(on)) == 2
    owner.post(f"/admin/sponsor/card/{rows(on)[0]['id']}/drop")
    assert get(on, made[0]).status_code == get(on, "/" + mine).status_code == 404


def test_waiting_gives_up(on, afdian, made):  # noqa: F811
    """一直对不上的，页面不再自己刷新，也不再替他去问。"""
    for _ in range(40):
        assert "refresh" in get(on, made[0]).text
    on.kit.plugins[0].book.gifts.asked, many = 0.0, len(afdian.asked)
    got = get(on, made[0]).text
    assert "refresh" not in got and "订单号" in got and len(afdian.asked) == many
    buy(afdian, link=made[0])
    tick(on)
    assert 'alt="小明"' in get(on, made[0]).text


# ---------- 压缩包 ----------
def test_few_downloads_at_once(on, owner, afdian, made, walls):  # noqa: F811
    """同时只发两个，一次只读一张；发完、断了都把位子还回来。"""
    put(owner, "路灯壁纸", name="二.png", body=PNG + b"2" * 1000)
    buy(afdian, link=made[0])
    tick(on)
    gid = next(x["id"] for x in owner.get("/admin/sponsor").json()["gifts"] if x["title"] == "路灯壁纸")
    at, key, book = f"/sponsor/card/{made[0].rsplit('/', 1)[1]}/{gid}.zip", made[0].rsplit("/", 1)[1], on.kit.plugins[0].book
    some = []
    for _ in range(2):
        with on.site.session() as db:
            some.append(book.gifts.file(db, key, f"{gid}.zip")[0])
    assert on.client(None).get(at).status_code == 429 and len(next(some[0])) < 1000
    some.pop(0)
    got = on.client(None).get(at)
    assert got.status_code == 200 and len(zipfile.ZipFile(io.BytesIO(got.content)).namelist()) == 2 and zipfile.ZipFile(io.BytesIO(got.content)).testzip() is None
    some.clear()
    for _ in range(5):  # 一连上就断开的，马上还位子
        with on.site.session() as db:
            book.gifts.file(db, key, f"{gid}.zip")
    assert book.gifts.zips == {} and on.client(None).get(at).status_code == 200
