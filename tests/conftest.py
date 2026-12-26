"""假站点由框架带着，这里补上假的加密、假的网站仓库和假的爱发电。"""
import json
import threading
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from eavekit import Kit, Refuse, testing
from fastapi import Depends, FastAPI, Request
from sqlalchemy import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import UpdateBase

from eavekit_sponsor import Sponsor, service
from eavekit_sponsor.afdian import Afdian as Real
from eavekit_sponsor.afdian import sign
from eavekit_sponsor.store import pulse

# 能力由假的站点自己给，和真站点在 site.toml 里写 [replace] 一样
OURS = {"eavekit/eavekit-plugin-safety": "site", "eavekit/eavekit-plugin-publish": "site"}
PLAN = "ab" * 16
EVE = 1798128000_000  # 2026-12-25 00:00，北京时间
LIST = """# 赞助页
show: true
text: |
  第一行
  第二行

# 赞助过的人
people:
  - { name: 小甲, date: 2025-01-01, amount: '3.00', way: 微信 }

# 点 Star
star: 觉得有用
"""


class Safe:
    def seal(self, use, text):
        return f"{use}|{text[::-1]}"

    def open(self, use, sealed):
        if not sealed.startswith(f"{use}|"):
            raise ValueError(use)
        return sealed.removeprefix(f"{use}|")[::-1]

    def tag(self, use, value):
        return sha256(f"{use}{value}".encode()).hexdigest()


class Content:
    """能力 content，写的马上生效。"""
    on = True

    def __init__(self):
        self.files, self.said = {"data/sponsor.yml": LIST.encode()}, []

    @property
    def text(self):
        return self.files["data/sponsor.yml"].decode()

    def read(self, db, path):
        return self.files.get(path)

    def write(self, db, files, expect, message, post=""):
        for path, old in expect.items():
            if sha256(self.files[path]).hexdigest()[:16] != old:
                raise Refuse("改过了", 409)
        self.files |= files
        self.said.append(message)


def order(at="20261225120000", note="", amount="5.00", **more):
    return {"out_trade_no": f"{at}1083454010626", "user_id": "secret-user", "user_private_id": "secret-private", "plan_id": "p", "month": 1, "total_amount": amount,
            "show_amount": amount, "status": 2, "remark": note, "redeem_id": "", "product_type": 0, "discount": "0.00", "sku_detail": [],
            "address_person": "收件的人", "address_phone": "13800000000", "address_address": "某某路 1 号", **more}


class Afdian:
    """假的爱发电：真的听一个端口，核对签名，一页两笔。"""

    def __init__(self):
        self.orders, self.asked, self.reply = [], [], None  # reply 是 (状态码, 头, 内容)，写了就照着回
        self.plan = {"plan_id": PLAN, "name": "修一段屋檐", "reply_content": "谢谢！", "replay_random_content": "旧码一\n旧码二"}
        self.sent, self.wrong = {}, {}  # 每单自动回复了什么；哪个接口照着回什么
        self.nicks, self.told, self.telling = {"secret-user": "爱点灯的人"}, [], None  # telling 是发私信时照着回的，写 "断" 是收到了却不回话
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
                body = json.loads(raw)
                fake.asked.append((self.path, raw))
                if self.path.endswith("/send-msg"):
                    fake.told.append(json.loads(body["params"]))
                    if fake.telling == "断":
                        return
                what = self.path.rsplit("/", 1)[1]
                status, head, said = (what == "send-msg" and fake.telling) or fake.wrong.get(what) or fake.reply or (200, {}, fake.answer(body, what))
                self.send_response(status)
                for k, v in head.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(said.encode())

            def log_message(self, *_):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, body, what="query-order"):
        if body["sign"] != sign("token-x", "user-x", body["params"], body["ts"]):
            return json.dumps({"ec": 400005, "em": "sign validation failed", "data": {"debug": "token-x"}})
        if what == "send-msg":
            return json.dumps({"ec": 200, "em": "ok", "data": {}})
        asked = json.loads(body["params"])
        if what == "query-plan":
            return json.dumps({"ec": 200, "em": "ok", "data": {"plan": self.plan}})
        if what == "update-plan-reply":
            assert set(asked) == {"plan_id", "auto_random_reply", "update_random_reply_type"} and asked["update_random_reply_type"] == "append"
            self.plan["replay_random_content"] = "\n".join(filter(None, (self.plan["replay_random_content"], asked["auto_random_reply"])))
            return json.dumps({"ec": 200, "em": "ok", "data": {}})
        if what == "query-random-reply":
            got = [{"out_trade_no": x, "content": self.sent[x]} for x in asked["out_trade_no"].split(",") if x in self.sent]
            return json.dumps({"ec": 200, "em": "ok", "data": {"list": got}})
        page = asked.get("page")
        if what == "query-sponsor":
            who = [{"user": {"user_id": k, "name": v, "avatar": ""}} for k, v in self.nicks.items()]
            return json.dumps({"ec": 200, "em": "ok", "data": {"list": who[page * 2 - 2:page * 2], "total_count": len(who), "total_page": (len(who) + 1) // 2}})
        if "out_trade_no" in asked:
            got = [x for x in self.orders if x["out_trade_no"] == asked["out_trade_no"]]
            return json.dumps({"ec": 200, "em": "ok", "data": {"list": got, "total_count": len(got), "total_page": 1}})
        rows = sorted(self.orders, key=lambda x: x["out_trade_no"], reverse=True)
        return json.dumps({"ec": 200, "em": "ok", "data": {"list": rows[page * 2 - 2:page * 2], "total_count": len(rows), "total_page": (len(rows) + 1) // 2}})


@pytest.fixture
def afdian():
    it = Afdian()
    yield it
    it.server.shutdown()
    it.server.server_close()


@pytest.fixture
def content():
    return Content()


class Reading(Session):
    """只能读的连接。"""

    def execute(self, statement, *a, **k):
        assert not isinstance(statement, UpdateBase) and getattr(statement, "_for_update_arg", None) is None, "GET 请求里写库了"
        return super().execute(statement, *a, **k)

    def flush(self, *a, **k):
        assert not (self.new or self.dirty or self.deleted), "GET 请求里写库了"
        super().flush(*a, **k)


class Site(testing.Site):
    """和正式的后台一样，GET 只给能读的连接。"""

    def db(self):
        def get(request: Request):
            with Reading(self.engine()) if request.method == "GET" else self.session() as db:
                yield db

        return Depends(get)


@pytest.fixture
def lab(tmp_path, afdian, content, monkeypatch):
    # 测试里的假爱发电没有证书
    monkeypatch.setattr(service, "Afdian", lambda _, *who: Real(afdian.url, *who))
    site = Site(tmp_path, {"step_up"})
    site.stored |= {"sponsor_user": "user-x", "sponsor_token": "token-x", "sponsor_since": "2026-12-25"}
    kit = Kit(site, [Sponsor()], {"vault": Safe(), "content": content}, replace=OURS)
    kit.prepare()
    # 钟停在 12 月 25 日零点，之前一直查得好好的
    now = [EVE]
    monkeypatch.setattr(service, "now_ms", lambda: now[0])
    with site.session() as db:
        db.execute(insert(pulse).values(id=1, beat=EVE, done=EVE, floor=0, mark=Safe().tag("sponsor.key", "same")))
        db.commit()
    it = testing.Lab(site, kit, FastAPI())
    it.now = now
    kit.plugins[0].book.met = True
    it.app.include_router(kit.router())
    kit.start()
    yield it
    kit.stop()
    site.engine().dispose()


@pytest.fixture
def owner(lab):
    return lab.client("sponsor:manage")
