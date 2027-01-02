"""问爱发电有哪些订单、赞助的人叫什么，替站长发私信。令牌只用来算签名，不发出去。

接口照 https://afdian.com/p/9c65d9cc617011ed81c352540025c377 写的。私信只能发文字。"""
import hashlib
import json
import math
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.client import HTTPException

from .text import T

PAGES = 20  # 最多翻几页，一页 50 笔
BIG = 4_000_000  # 一次回应最多读多少字节
SAYS = {400001: T("afdian.part"), 400002: T("afdian.clock"),
        400004: T("afdian.token"), 400005: T("afdian.sign")}

QUIET = {400004, 400005}  # 这两样的原因已经清楚，爱发电的原话里又可能带着算签名的那串字，不显示


def clean(text: object) -> str:
    """坏掉的半个字符存不进数据库，换成问号。"""
    return str(text or "").encode("utf-8", "replace").decode().replace("\0", "").strip()


class Trouble(Exception):
    """没查成。信息给站长看，不含账号和令牌。said 是爱发电自己的说明，只给页面看，不进日志。"""
    said = ""

    @property
    def why(self) -> str:
        """自己写的那句，能换语言。"""
        return self.args[0]

    @property
    def whole(self) -> str:
        return T("afdian.whole", why=self.why, said=self.said) if self.said else self.why


class Garbled(Trouble):
    """连上了，返回的不是认得的格式，多半是接口地址不对。"""

    def __init__(self) -> None:
        super().__init__(T("afdian.garbled"))


class Unreached(Trouble):
    """没连上。"""

    def __init__(self) -> None:
        super().__init__(T("afdian.away"))


class Refused(Trouble):
    """爱发电明白说了不行，这一次肯定没办成。别的 Trouble 可能已经办了，只是没听到回音。code 是爱发电给的编号，没给是 0。"""

    def __init__(self, why: str, code: int = 0, said: str = ""):
        super().__init__(why)
        self.code, self.said = code, said


@dataclass(frozen=True)
class Order:
    number: str
    day: str  # 2026-12-25，订单号的写法不认得时是空的
    amount: str
    note: str
    who: str  # 对方的 user_id，查昵称和发私信要用
    each: float  # 平均一个月多少元
    at: int  # 下单的时刻，毫秒，不认得是 0
    plan: str = ""  # 哪个方案，自选金额的是空的
    months: int = 1


class _Stay(urllib.request.HTTPRedirectHandler):
    """不跟着跳转：签过名的请求只发给设置里写的那个地址。"""

    def redirect_request(self, *_):
        return None


_open = urllib.request.build_opener(_Stay).open


def sign(token: str, user: str, params: str, ts: int) -> str:
    return hashlib.md5(f"{token}params{params}ts{ts}user_id{user}".encode(), usedforsecurity=False).hexdigest()


def moment(number: str) -> datetime | None:
    """订单号前 14 位是下单的时间，北京时间，例如 20210623213837。"""
    try:
        return datetime.strptime(number[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone(timedelta(hours=8))) if re.match(r"20\d{12}", number, re.ASCII) else None
    except ValueError:
        return None


def day_of(number: str) -> str:
    return when.strftime("%Y-%m-%d") if (when := moment(number)) else ""


def read(raw: dict) -> Order | None:
    """只挑出用得到的几样。没付成的、卖东西的、用兑换码的不算赞助。收件人、电话、地址不往外带。"""
    amount = str(raw.get("total_amount", ""))
    if raw.get("status") != 2 or raw.get("product_type", 0) != 0 or not re.fullmatch(r"\d{1,7}(\.\d{1,2})?", amount, re.ASCII) or float(amount) == 0:
        return None
    number, months = clean(raw["out_trade_no"]), raw.get("month")
    months = months if type(months) is int and 0 < months <= 120 else 1
    return Order(number, day_of(number), f"{float(amount):.2f}", clean(raw.get("remark")), clean(raw.get("user_id")), float(amount) / months,
                 int(when.timestamp() * 1000) if (when := moment(number)) else 0, clean(raw.get("plan_id")), months)


class Afdian:
    def __init__(self, base: str, user: str, token: str):
        self.url, self.user, self.token = f"{base.rstrip('/')}/api/open/", user, token

    def _ask(self, what: str, **told) -> dict:
        params, ts = json.dumps(told), int(time.time())
        body = {"user_id": self.user, "params": params, "ts": ts, "sign": sign(self.token, self.user, params, ts)}
        ask = urllib.request.Request(self.url + what, json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "eavekit-sponsor"})
        try:
            with _open(ask, timeout=20) as got:
                said = json.loads(got.read(BIG))
        except urllib.error.HTTPError as e:
            e.close()
            if 300 <= e.code < 400:
                raise Refused(T("afdian.moved")) from None
            raise (Refused if e.code < 500 and e.code != 408 else Trouble)(T("afdian.status", code=e.code)) from None
        except (ValueError, RecursionError):
            raise Garbled() from None
        except (OSError, HTTPException):
            raise Unreached() from None
        code = said.get("ec") if isinstance(said, dict) else None
        if type(code) is not int:
            raise Garbled()
        if code != 200:
            raise Refused(SAYS.get(code, T("afdian.refused", code=code)), code, "" if code in QUIET else self._words(said, told))
        return said.get("data")

    def _words(self, said: dict, told: dict) -> str:
        """爱发电说为什么不行。账号、令牌、发出去的内容和别的长串都盖掉；debug、request 里有算签名的那串字，不看。"""
        data = said.get("data")
        text = "，".join(  # i18n: 爱发电的原话
            clean(x) for x in (said.get("em"), data.get("explain") if isinstance(data, dict) else "") if isinstance(x, str) and x.strip())
        for secret in (self.token, self.user, *map(str, told.values())):
            text = text.replace(secret, "…") if len(secret) > 3 else text
        return " ".join(re.sub(r"[\w-]{20,}", "…", text, flags=re.ASCII).split())[:200]

    def _pages(self, what: str, read: Callable, enough: Callable[[list], bool]) -> list:
        """新的在前，翻到 enough 说够了为止。read 不要的给 None。"""
        out = []
        for page in range(1, PAGES + 1):
            data = self._ask(what, page=page)
            try:
                rows, pages = [read(x) for x in data["list"]], data["total_page"]
                last = not math.isfinite(pages) or page >= pages
            except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                raise Garbled() from None
            found = [x for x in rows if x]
            out += found
            if last or not rows or enough(found):
                break
        return out

    def orders(self, enough: Callable[[Order], bool]) -> list[Order]:
        """翻到有一笔 enough 说够了为止。"""
        return self._pages("query-order", read, lambda found: any(map(enough, found)))

    def order(self, number: str) -> Order | None:
        """按订单号查一笔，没有就是 None。"""
        data = self._ask("query-order", out_trade_no=number)
        try:
            return next((x for x in map(read, data["list"]) if x and x.number == number), None)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise Garbled() from None

    def nicks(self, who: set[str]) -> dict[str, str]:
        """这几个人的昵称。翻完也没有的不在里面。"""
        left = set(who)

        def met(found: list[tuple[str, str]]) -> bool:
            left.difference_update(x for x, _ in found)
            return not left

        got = self._pages("query-sponsor", lambda x: (clean(x["user"]["user_id"]), clean(x["user"]["name"])[:100]), met) if left else []
        return {x: name for x, name in got if x in who}

    def ping(self) -> None:
        """只读第一页订单，看账号和接口通不通。"""
        got = self._ask("query-order", page=1)
        if not (isinstance(got, dict) and isinstance(got.get("list"), list)):
            raise Garbled()

    def plan(self, plan: str) -> dict[str, str]:
        """方案的名字、固定的自动回复和随机回复，只读。看不出随机回复是什么就算没读到，不能当成空的。"""
        data = self._ask("query-plan", plan_id=plan)
        got = data.get("plan") if isinstance(data, dict) else None
        if not isinstance(got, dict) or got.get("plan_id") != plan or not (keys := [k for k in ("replay_random_content", "reply_random_content") if k in got]):
            raise Garbled()
        if not all(isinstance(got.get(k), str | None) for k in (keys[0], "reply_content", "name")):
            raise Garbled()
        return {"name": clean(got.get("name")), "reply": got.get("reply_content") or "", "random": got[keys[0]] or ""}

    def append(self, plan: str, lines: list[str]) -> None:
        """往随机回复末尾加几行。只有追加这一种写法，固定的自动回复不传，平台就不动它。"""
        self._ask("update-plan-reply", plan_id=plan, auto_random_reply="\n".join(lines), update_random_reply_type="append")

    def replies(self, numbers: list[str]) -> dict[str, str]:
        """这几单各发了哪条随机回复。没有的不在里面。"""
        out = {}
        for at in range(0, len(numbers), 50):
            data = self._ask("query-random-reply", out_trade_no=",".join(numbers[at:at + 50]))
            try:
                out |= {clean(x["out_trade_no"]): clean(x["content"]) for x in data["list"]}
            except (KeyError, TypeError):
                raise Garbled() from None
        return {x: text for x, text in out.items() if text and x in numbers}

    def tell(self, who: str, text: str) -> None:
        """以站长的名义发一条私信。抛 Refused 是没发成，抛别的 Trouble 是不知道发没发成。"""
        self._ask("send-msg", recipient=who, content=text)
