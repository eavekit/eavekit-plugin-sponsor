"""测试连接：逐项看设置对不对、爱发电通不通、感谢卡的网址能不能打开。只读，不改数据，也不发私信。"""
import socket
import ssl
import urllib.error
import urllib.request
from http.client import HTTPException
from ipaddress import ip_address
from urllib.parse import urlsplit

from eavekit import Refuse

from .afdian import Garbled, Refused, Trouble, Unreached, _open
from .text import T

PNG = b"\x89PNG\r\n\x1a\n"
PAGE = b"<!doctype html>"[:len(PNG)]
CLOCK, NO_TOKEN, BAD_SIGN = 400002, 400004, 400005  # 爱发电给的编号


def item(name: str, ok: bool | None, why: str = "") -> dict:
    """ok 是 None 就是没有查，why 里写为什么。"""
    return {"name": name, "ok": ok, "why": why}


def account(book) -> list[dict]:
    """user_id、Token 和接口地址，问一次爱发电就都知道。"""
    names = ("user_id", "Token", T("check.api"))
    user, token = book.conf("user").strip(), book.conf("token").strip()
    if not book.conf("api").startswith("https://"):
        return [*(item(x, None, T("check.api.first")) for x in names[:2]), item(names[2], False, T("check.api.https"))]
    if not (user and token):
        return [*(item(x, None if v else False, T("check.other") if v else T("check.blank")) for x, v in zip(names, (user, token), strict=False)),
                item(names[2], None, T("check.both"))]
    try:
        book.afdian.ping()
    except Refused as e:
        if e.code in (NO_TOKEN, BAD_SIGN):
            why = T("check.sign") if e.code == BAD_SIGN else T("check.token")
            return [item(names[0], False, why), item(names[1], False, why), item(names[2], True)]
        return [*(item(x, None, T("check.later")) for x in names[:2]), item(names[2], False, T("check.clock") if e.code == CLOCK else e.whole)]
    except Trouble as e:
        whys = {Garbled: T("check.garbled"), Unreached: T("check.away")}
        why = whys.get(type(e)) or T("check.retry", why=e.why)
        return [*(item(x, None, T("check.later")) for x in names[:2]), item(names[2], False, why)]
    return [item(x, True) for x in names]


def where(host: str) -> list[str]:
    """这个域名指到哪些地址。"""
    return [x[4][0] for x in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]


def reach(link: str) -> str:
    """从服务器上打开这张图，打不开就说为什么。"""
    try:
        if not any(ip_address(x.split("%")[0]).is_global for x in where(urlsplit(link).hostname)):
            return T("reach.inside")
        with _open(urllib.request.Request(link, headers={"User-Agent": "eavekit-sponsor"}), timeout=8) as got:
            return "" if got.read(len(PNG)) in (PNG, PAGE) else T("reach.other")
    except urllib.error.HTTPError as e:
        e.close()
        if 300 <= e.code < 400:
            return T("reach.moved")
        return T("reach.none") if e.code == 404 else T("reach.status", code=e.code)
    except (OSError, HTTPException, ValueError) as e:
        cause = getattr(e, "reason", e)
        if isinstance(cause, socket.gaierror | UnicodeError):
            return T("reach.dns")
        if isinstance(cause, ssl.SSLCertVerificationError):
            return T("reach.cert")
        return T("reach.away")


def run(book, db) -> dict:
    """逐项查一遍。link 是一张测试用的卡，十几分钟后失效。"""
    links, plan = book.cards.links, []
    if links.on and book.conf("user").strip() and book.conf("token").strip():
        try:
            links.check(db, settled=False)
            plan = [item(T("set.card_plan"), True)]
        except Refuse as e:
            plan = [item(T("set.card_plan"), False, e.why)]
    since, at = book.conf("since").strip(), book.conf("card_at").strip()
    try:
        book.taken(db)
        listed = item(T("set.file"), True)
    except Refuse as e:
        listed = item(T("set.file"), False, e.why)
    link = book.cards.sample() if book.cards.home() else ""
    book.kit.host.release(db)  # 下面要连外面，不占着数据库
    right = book.is_day(since)
    card = item(T("check.at"), None, T("check.at.blank"))
    if at:
        why = reach(link) if link else T("check.at.form")
        card = item(T("check.at"), not why, why)
    began = item(T("set.since"), right, "" if right else T("check.day.form") if since else T("check.day.blank"))
    return {"items": [*account(book), began, listed, card, *plan], "link": link}
