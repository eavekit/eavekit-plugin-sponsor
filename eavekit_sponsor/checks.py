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

PNG = b"\x89PNG\r\n\x1a\n"
PAGE = b"<!doctype html>"[:len(PNG)]
CLOCK, NO_TOKEN, BAD_SIGN = 400002, 400004, 400005  # 爱发电给的编号
DEV = "爱发电的开发者页面"


def item(name: str, ok: bool | None, why: str = "") -> dict:
    """ok 是 None 就是没有查，why 里写为什么。"""
    return {"name": name, "ok": ok, "why": why}


def account(book) -> list[dict]:
    """user_id、Token 和接口地址，问一次爱发电就都知道。"""
    names = ("user_id", "Token", "爱发电接口")
    user, token = book.conf("user").strip(), book.conf("token").strip()
    if not book.conf("api").startswith("https://"):
        return [*(item(x, None, "请先修正接口地址") for x in names[:2]), item(names[2], False, "接口地址须以 https:// 开头，一般填写 https://afdian.com")]
    if not (user and token):
        return [*(item(x, None if v else False, "另一项填写后才能检查" if v else f"未填写，请到{DEV}获取") for x, v in zip(names, (user, token), strict=False)),
                item(names[2], None, "填写 user_id 和 Token 后才能检查")]
    try:
        book.afdian.ping()
    except Refused as e:
        if e.code in (NO_TOKEN, BAD_SIGN):
            why = f"user_id 与 Token 不匹配，请到{DEV}核对这两项，或重新生成 Token" if e.code == BAD_SIGN else f"此账号没有有效的 Token，请核对 user_id，或到{DEV}重新生成 Token"
            return [item(names[0], False, why), item(names[1], False, why), item(names[2], True)]
        return [*(item(x, None, "接口恢复正常后才能检查") for x in names[:2]), item(names[2], False, "服务器时间不准确，请校准服务器时间" if e.code == CLOCK else e.whole)]
    except Trouble as e:
        whys = {Garbled: "爱发电返回的内容无法识别，请检查接口地址，或稍后重试", Unreached: "无法连接爱发电，请检查接口地址，或稍后重试"}
        why = whys.get(type(e)) or f"{e}，请检查接口地址，或稍后重试"
        return [*(item(x, None, "接口恢复正常后才能检查") for x in names[:2]), item(names[2], False, why)]
    return [item(x, True) for x in names]


def where(host: str) -> list[str]:
    """这个域名指到哪些地址。"""
    return [x[4][0] for x in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]


def reach(link: str) -> str:
    """从服务器上打开这张图，打不开就说为什么。"""
    try:
        if not any(ip_address(x.split("%")[0]).is_global for x in where(urlsplit(link).hostname)):
            return "域名指向内网地址，其他人无法打开，请检查域名解析"
        with _open(urllib.request.Request(link, headers={"User-Agent": "eavekit-sponsor"}), timeout=8) as got:
            return "" if got.read(len(PNG)) in (PNG, PAGE) else "打开的不是感谢卡，请检查地址前缀和网关配置"
    except urllib.error.HTTPError as e:
        e.close()
        if 300 <= e.code < 400:
            return "地址跳转到了别处，请检查网关配置"
        return "找不到感谢卡，请检查地址前缀，使用专属域名时请按说明配置网关" if e.code == 404 else f"网关返回 {e.code}，请检查网关配置"
    except (OSError, HTTPException, ValueError) as e:
        cause = getattr(e, "reason", e)
        if isinstance(cause, socket.gaierror | UnicodeError):
            return "域名无法解析，请检查域名解析"
        if isinstance(cause, ssl.SSLCertVerificationError):
            return "HTTPS 证书无效，请检查证书是否包含此域名"
        return "服务器无法连接此地址，请打开下方的测试卡片确认"


def run(book, db) -> dict:
    """逐项查一遍。link 是一张测试用的卡，十几分钟后失效。"""
    links, plan = book.cards.links, []
    if links.on and book.conf("user").strip() and book.conf("token").strip():
        try:
            links.check(db, settled=False)
            plan = [item("谢礼页方案", True)]
        except Refuse as e:
            plan = [item("谢礼页方案", False, e.why)]
    since, at = book.conf("since").strip(), book.conf("card_at").strip()
    try:
        book.taken(db)
        listed = item("名单文件", True)
    except Refuse as e:
        listed = item("名单文件", False, e.why)
    link = book.cards.sample() if book.cards.home() else ""
    book.kit.host.release(db)  # 下面要连外面，不占着数据库
    right = book.is_day(since)
    card = item("感谢卡地址", None, "未填写，不送感谢卡时可以留空")
    if at:
        why = reach(link) if link else "格式错误，应为 https://thanks.example.com/card"
        card = item("感谢卡地址", not why, why)
    began = item("赞助起始日期", right, "" if right else "格式应为 2026-01-31" if since else "未填写，填写后才会查询赞助")
    return {"items": [*account(book), began, listed, card, *plan], "link": link}
