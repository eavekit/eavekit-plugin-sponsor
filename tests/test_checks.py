import socket
import ssl
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from sqlalchemy import select

from eavekit_sponsor import card, checks
from eavekit_sponsor.store import cards, orders, pulse


def ask(owner):
    got = owner.post("/admin/sponsor/check")
    assert got.status_code == 200
    return {x["name"]: (x["ok"], x["why"]) for x in got.json()["items"]}


def everything(lab):
    with lab.site.session() as db:
        return [db.execute(select(t)).all() for t in (cards, orders, pulse)]


# ---------- 测试连接 ----------
def test_all_good_and_nothing_changes(lab, owner, afdian, monkeypatch):
    lab.site.stored["sponsor_card_at"] = "https://thanks.example.com/card"
    asked = []
    monkeypatch.setattr(checks, "reach", lambda link: asked.append(link) or "")
    before = everything(lab)
    assert all(ok is True and not why for ok, why in ask(owner).values())
    assert everything(lab) == before and afdian.told == []
    assert [path for path, _ in afdian.asked] == ["/api/open/query-order"] and lab.kit.plugins[0].book.failed == 0
    # 真的能打开的一张，过一阵就不认了
    here = asked[0].replace("https://thanks.example.com/card", "/sponsor/card")
    got = lab.client(None).get(here)
    assert got.status_code == 200 and got.content.startswith(checks.PNG)
    monkeypatch.setattr("eavekit_sponsor.cards.now_ms", lambda: 0)
    assert lab.client(None).get(here).status_code == 404


def test_nothing_filled(lab, owner, afdian):
    lab.site.stored |= {"sponsor_user": "", "sponsor_token": "", "sponsor_since": ""}
    got = ask(owner)
    assert [got[x][0] for x in ("user_id", "Token", "爱发电接口", "赞助起始日期", "名单文件", "感谢卡地址")] == [False, False, None, False, True, None]
    assert afdian.asked == []
    lab.site.stored["sponsor_user"] = "user-x"
    got = ask(owner)
    assert got["user_id"][0] is None and got["Token"][0] is False


def test_wrong_token(lab, owner):
    lab.site.stored["sponsor_token"] = "typo"
    got = ask(owner)
    assert got["user_id"][0] is got["Token"][0] is False and got["爱发电接口"][0] is True and "typo" not in str(got)


@pytest.mark.parametrize("reply,says", [((302, {"Location": "https://elsewhere.example.com"}, ""), "接口地址"), ((500, {}, ""), "500"), ((200, {}, "<html>"), "无法识别"),
                                        ((200, {}, '{"ec": 200, "data": []}'), "无法识别"), ((200, {}, '{"ec": 400002}'), "时间")])
def test_wrong_place(lab, owner, afdian, reply, says):
    afdian.reply = reply
    got = ask(owner)
    assert got["爱发电接口"][0] is False and says in got["爱发电接口"][1] and got["user_id"][0] is got["Token"][0] is None


def test_cannot_connect(lab, owner, afdian, monkeypatch):
    def broken(*_, **__):
        raise OSError
    monkeypatch.setattr("eavekit_sponsor.afdian._open", broken)
    assert ask(owner)["爱发电接口"] == (False, "无法连接爱发电，请检查接口地址，或稍后重试")


def test_wrong_settings(lab, owner, content, afdian):
    lab.site.stored |= {"sponsor_api": "http://afdian.com", "sponsor_since": "昨天", "sponsor_card_at": "thanks.example.com"}
    content.files.clear()
    got = ask(owner)
    assert [got[x][0] for x in ("爱发电接口", "赞助起始日期", "名单文件", "感谢卡地址")] == [False] * 4 and afdian.asked == []


@pytest.mark.parametrize("path", ["/admin/sponsor/check", "/admin/sponsor/card/preview"])
def test_only_the_owner(lab, path):
    assert [lab.client(who).post(path, json={"name": "小明"}).status_code for who in (None, "")] == [401, 403]


# ---------- 感谢卡的网址 ----------
@pytest.fixture
def gate(monkeypatch):
    """假的网关，reply 是 (状态码, 头, 内容)。"""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, head, said = Handler.reply
            self.send_response(status)
            for k, v in head.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(said)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setattr(checks, "where", lambda host: ["1.1.1.1"])
    Handler.link = f"http://127.0.0.1:{server.server_port}/card/x.png"
    yield Handler
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("reply,says", [((200, {}, checks.PNG + b"more"), ""), ((200, {}, b"<html>"), "不是感谢卡"), ((302, {"Location": "/"}, b""), "跳转"),
                                        ((404, {}, b""), "找不到"), ((502, {}, b""), "502")])
def test_gate(gate, reply, says):
    gate.reply = reply
    got = checks.reach(gate.link)
    assert says in got if says else got == ""


def test_inside_only(gate, monkeypatch):
    gate.reply = (200, {}, checks.PNG)
    monkeypatch.setattr(checks, "where", lambda host: ["10.0.0.2", "fe80::1%eth0"])
    assert "内网" in checks.reach(gate.link)


@pytest.mark.parametrize("wrong,says", [(socket.gaierror(), "无法解析"), (urllib.error.URLError(ssl.SSLCertVerificationError()), "证书"), (TimeoutError(), "无法连接")])
def test_cannot_reach(monkeypatch, wrong, says):
    def broken(host):
        raise wrong
    monkeypatch.setattr(checks, "where", broken)
    assert says in checks.reach("https://thanks.example.com/card/x.png")


# ---------- 预览 ----------
def test_preview_is_the_real_one(lab, owner, afdian):
    """什么都没填也能看，和寄出去的一模一样，不留下东西。"""
    from base64 import b64decode
    lab.site.stored |= {"sponsor_user": "", "sponsor_token": "", "sponsor_since": ""}
    before = everything(lab)
    got = owner.post("/admin/sponsor/card/preview", json={"name": " 小明🎉", "by": "屋檐"})
    assert got.status_code == 200 and b64decode(got.json()["png"]) == card.draw("小明", lab.site.now().strftime("%Y-%m-%d"), "屋檐")
    assert everything(lab) == before and afdian.asked == []
    assert owner.post("/admin/sponsor/card/preview", json={"name": "ᕙ"}).status_code == 422
    assert owner.post("/admin/sponsor/card/preview", json={"name": " "}).status_code == 422
