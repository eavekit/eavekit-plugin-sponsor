"""谢礼页：一个链接打开就是这个人的页面，按他赞助的档位和月份给东西。没有登录，凭猜不到的链接看。

同一个人的几笔赞助靠用户编号的指纹认出来，打开哪一条都是同一页。只给本人看，页面不写金额。"""
import re
import threading
import time
import zipfile
from base64 import b64decode
from collections import Counter
from collections.abc import Iterator
from datetime import date, timedelta
from itertools import chain

from eavekit import Refuse
from sqlalchemy import delete, func, insert, select

from . import card
from .afdian import Trouble, moment
from .cards import CARD, NAME, NOBODY
from .store import cards
from .store import gifts as t
from .text import T

LARGE, ALL = 3 << 20, 60 << 20  # 一张最大多少，一共最多多少，字节
KINDS = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"GIF8": "gif", b"RIFF": "webp"}
TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
TRIES, EVERYONE, SPAN = 8, 100, 600  # 一个地址、所有人一共，多少秒里最多试几次订单号
WAIT = 40  # 等着的页面看了几次还没对上，就不再自己刷新、不再去问
ZIPS, LONG = 2, 120  # 同时最多发几个压缩包；多少秒还没发完的不再占位子
GAP = 20  # 有人打开还没写名字的页面，隔几秒才再问一次爱发电
LOST = T("find.none")
WALL, LAMP = "名字壁纸", "灯笼"  # i18n: 设置里的写法。和感谢卡一样，档位里认得的。别的都当成要寄的东西
NAMED = {CARD: T("named.card"), WALL: T("named.wall"), LAMP: T("named.lamp")}
TIER = re.compile(r"(\d{1,6})(?:\s*元\s*|\s+)(\S.{0,39})", re.ASCII)  # i18n: 认设置用
JOINED = re.compile(rf"\d\s*元?\s*(?:{CARD}|{WALL}|{LAMP})")  # i18n: 认设置用。两项写到一起了
MONTH = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])", re.ASCII)


class Tries:
    """数一段时间里试了几次。只在内存里，重启就清零。"""

    def __init__(self):
        self.lock, self.since, self.many = threading.Lock(), 0.0, Counter()

    def ok(self, who: str) -> bool:
        with self.lock:
            if time.monotonic() - self.since > SPAN or not self.since:
                self.since, self.many = time.monotonic(), Counter()
            self.many[who] += 1
            self.many[""] += 1
            return self.many[who] <= TRIES and self.many[""] <= EVERYONE


class Pipe:
    """给 zipfile 写的，写进来的马上拿走，不攒整个包。"""

    def __init__(self):
        self.some = []

    def write(self, data) -> int:
        self.some.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        out, self.some = b"".join(self.some), []
        return out


class Gifts:
    def __init__(self, book):
        self.book, self.tries, self.asked = book, Tries(), 0.0
        self.waits, self.lock, self.zips = Counter(), threading.Lock(), {}  # 每条等了几次；正在发的压缩包，什么时候开始的

    # ---------- 档位 ----------
    def tiers(self) -> list[tuple[int, str]]:
        """每月满多少元给什么，少的在前。写错的跳过，由 wrong 提醒。"""
        return sorted((int(hit[1]), hit[2].strip()) for x in self.book.conf("card_tiers") if (hit := TIER.fullmatch(x.strip())) and not JOINED.search(hit[2]))

    def wrong(self) -> bool:
        return len(self.tiers()) != len(self.book.conf("card_tiers"))

    def enough(self, each: float, what: str) -> bool:
        """一个月这么多，够不够得上这一样。档位里没写的谁都没有。"""
        return any(each >= least for least, name in self.tiers() if name == what)

    # ---------- 站长放的图 ----------
    def look(self, db) -> list[dict]:
        """每组一条，同名、同档、同月份的是一组。"""
        out = {}
        for x in db.execute(select(t.c.id, t.c.title, t.c.least, t.c.month, t.c.name, t.c.size).order_by(t.c.least, t.c.month, t.c.id)):
            one = out.setdefault((x.title, x.least, x.month), {"id": x.id, "title": x.title, "least": x.least, "month": x.month, "files": 0, "size": 0})
            one["files"] += 1
            one["size"] += x.size
        return list(out.values())

    def add(self, db, title: str, least: int, month: str, name: str, ratio: int, data: str) -> None:
        title = " ".join(title.split())
        if not title:
            raise Refuse(T("gift.title"), 422)
        if month and not MONTH.fullmatch(month):
            raise Refuse(T("gift.month"), 422)
        try:
            body = b64decode(data, validate=True)
        except ValueError:
            raise Refuse(T("gift.read"), 422) from None
        kind = next((v for k, v in KINDS.items() if body.startswith(k)), "")
        if not kind or kind == "webp" and body[8:12] != b"WEBP":
            raise Refuse(T("gift.kind"), 422)
        if len(body) > LARGE:
            raise Refuse(T("gift.large", n=LARGE >> 20), 413)
        if (db.scalar(select(func.sum(t.c.size))) or 0) + len(body) > ALL:
            raise Refuse(T("gift.full", n=ALL >> 20), 413)
        stem = re.sub(r"[^\w-]+", "-", name.rsplit(".", 1)[0]).strip("-")[:60] or "图片"  # i18n: 存下来的文件名
        db.execute(insert(t).values(title=title, least=least, month=month, name=f"{stem}.{kind}", ratio=ratio, size=len(body), body=body, at=self.book.now()))

    def _group(self, db, gid: int):
        return db.execute(select(t.c.title, t.c.least, t.c.month).where(t.c.id == gid)).first()

    @staticmethod
    def _same(row):
        return (t.c.title == row.title, t.c.least == row.least, t.c.month == row.month)

    def drop(self, db, gid: int) -> str:
        """删掉一整组，返回标题。"""
        if not (row := self._group(db, gid)):
            raise Refuse(T("gift.gone"), 404)
        db.execute(delete(t).where(*self._same(row)))
        return row.title

    # ---------- 这个人有什么 ----------
    def _rows(self, db, key: str) -> list:
        """同一个人没撤掉的几笔，早的在前。链接不对抛 404。"""
        row = None
        if re.fullmatch(r"[\w-]{22}", key, re.ASCII):
            same = cards.c.id == at if (at := self.book.cards.links.owner(db, key)) else cards.c.key == key
            row = db.execute(select(cards).where(same)).first()
        if not row or row.state == "gone":
            raise Refuse(T("page.none"), 404)
        if not row.person:
            return [row]
        return db.execute(select(cards).where(cards.c.person == row.person, cards.c.state != "gone").order_by(cards.c.day, cards.c.id)).all()

    def _each(self, row) -> float:
        """平均一个月多少。以前的版本没记几个月，当成一个月。"""
        return float(row.amount) / (row.months or 1)

    def _may(self, rows: list, least: int, month: str) -> bool:
        """有没有哪一笔够这一档，按月的还要管得到那个月。"""
        for x in rows:
            if self._each(x) >= least:
                if not month:
                    return True
                if x.day and x.day[:7] <= month <= (date.fromisoformat(x.day) + timedelta(30 * (x.months or 1) - 1)).isoformat()[:7]:
                    return True
        return False

    def _name(self, rows: list) -> str:
        """最近一次留言里写的名字。没写的、还等站长看的，用“路过的人”。"""
        for x in reversed(rows):
            if x.state != "wait":
                try:
                    if (name := self.book.vault.open(NAME, x.name)) != NOBODY and not self.book.cards.refused(name):
                        return name
                except (ValueError, TypeError):
                    pass
        return NOBODY

    def _many(self, rows: list, today: str) -> int:
        """第几个月：付过几个月，但不超过从第一笔到现在过了几个月。"""
        days = [x.day for x in rows if x.day]
        if not days:
            return 1
        gone = (int(today[:4]) - int(days[0][:4])) * 12 + int(today[5:7]) - int(days[0][5:7]) + 1
        return max(1, min(sum(x.months or 1 for x in rows), gone))

    def page(self, db, key: str) -> dict | None:
        """整页要的。链接是真的、还没对上订单的，给 None。"""
        if self.book.cards.is_sample(key):
            return self._view(db, [], NOBODY, 1, self._today())
        try:
            rows = self._rows(db, key)
        except Refuse:
            if not self._pending(db, key):
                raise
            with self.lock:
                if len(self.waits) > 1000:
                    self.waits.clear()
                self.waits[key] += 1
            if not self.tired(key):
                self._ask(db)
            if self._pending(db, key):
                return None
            rows = self._rows(db, key)
        today = self._today()
        return self._view(db, rows, self._name(rows), self._many(rows, today), today)

    def tired(self, key: str) -> bool:
        """看了很多次还没对上的。定时查还会接着查，这里不再替他问。"""
        return self.waits[key] > WAIT

    def _today(self) -> str:
        return self.book.kit.host.now().strftime("%Y-%m-%d")

    def _pending(self, db, key: str) -> bool:
        links = self.book.cards.links
        return bool(re.fullmatch(r"[\w-]{22}", key, re.ASCII)) and links.on and links.ours(db, key) and not links.owner(db, key) and not db.scalar(
            select(cards.c.id).where(cards.c.key == key))

    def _ask(self, db) -> None:
        """刚付款就打开的，马上去查一次，不用等十分钟。几个人一起打开只查一次。

        看页面的请求，站点可能只给能读的连接，所以另开一条来写。先把手里这条还回去，写完再读才是新的。"""
        if self.asked and time.monotonic() - self.asked < GAP:
            return
        self.asked = time.monotonic()
        host = self.book.kit.host
        host.release(db)
        with host.session() as own:
            try:
                self.book.run(own)
            except Refuse:  # 没查成、正在查，页面过一会儿自己再来
                own.rollback()

    def _view(self, db, rows: list, name: str, many: int, today: str) -> dict:
        def has(what: str) -> bool:
            return any(self.enough(self._each(x), what) for x in rows) if rows else any(name == what for _, name in self.tiers())
        # 要寄的，只在付过的那几个月里写着
        post = [name for least, name in self.tiers() if name not in (CARD, WALL, LAMP) and (not rows or self._may(rows, least, today[:7]))]
        groups = {}
        for x in db.execute(select(t.c.id, t.c.title, t.c.least, t.c.month, t.c.name, t.c.ratio, t.c.size).order_by(t.c.least, t.c.id)):
            if x.month <= today[:7] and (not rows or self._may(rows, x.least, x.month)):
                groups.setdefault((x.title, x.least, x.month), []).append(x)
        sets = [{"id": xs[0].id, "title": k[0], "month": k[2], "size": sum(x.size for x in xs), "files": [{"id": x.id, "name": x.name, "ratio": x.ratio} for x in xs]}
                for k, xs in groups.items()]
        day = next((x.day for x in reversed(rows) if x.day), today)
        return {"name": name, "day": day, "many": many, "card": has(CARD), "wall": has(WALL), "post": post, "years": many // 12, "words": self.book.conf("card_page").strip(),
                "by": card.tidy(self.book.conf("card_by")[:40]),
                "sets": [x for x in sets if not x["month"]], "new": [x for x in sets if x["month"] == today[:7]],
                "old": sorted((x for x in sets if x["month"] and x["month"] < today[:7]), key=lambda x: x["month"], reverse=True)}

    # ---------- 页面上的图 ----------
    def file(self, db, key: str, what: str) -> tuple[bytes | Iterator[bytes], str, str]:
        """内容、类型、存下来叫什么。压缩包是一段段给的。不该看到的都是 404。"""
        got = self.page(db, key)
        if not got:
            raise Refuse(T("page.none"), 404)
        by = self.book.conf("card_by")
        if got["card"] and what == "card.png":
            return card.draw(got["name"], got["day"], by), "image/png", T("file.card")
        if got["wall"] and (hit := re.fullmatch(r"(phone|desk)\.png", what)):
            return card.wall(hit[1], got["name"]), "image/png", T("file.phone") if hit[1] == "phone" else T("file.desk")
        if got["years"] and what == "year.png":
            return card.year(got["name"], got["years"], got["day"], by), "image/png", T("file.year")
        sets = [*got["sets"], *got["new"], *got["old"]]
        if hit := re.fullmatch(r"(\d{1,9})\.zip", what, re.ASCII):
            one = next((x for x in sets if x["id"] == int(hit[1])), None)
            if one:
                self.book.kit.host.release(db)  # 边读边发，另开连接，不占着这条
                some = self._zip(one, self._seat())
                # 先读出第一段，这样对方还没开始收就断开的，位子也会马上还
                return chain([next(some)], some), "application/zip", f"{one['title']}.zip"
        if hit := re.fullmatch(r"(\d{1,9})\.(?:png|jpg|gif|webp)", what, re.ASCII):
            if one := next((f for x in sets for f in x["files"] if f["id"] == int(hit[1])), None):
                kind = one["name"].rsplit(".", 1)[1]
                return db.scalar(select(t.c.body).where(t.c.id == one["id"])), TYPES[kind], one["name"]
        raise Refuse(T("page.none"), 404)

    def _seat(self) -> object:
        """占一个发压缩包的位子。满了抛 429。断了没还的，过一会儿自己空出来。"""
        with self.lock:
            now = time.monotonic()
            self.zips = {k: at for k, at in self.zips.items() if now - at < LONG}
            if len(self.zips) >= ZIPS:
                raise Refuse(T("zip.busy"), 429)
            self.zips[seat := object()] = now
            return seat

    def _zip(self, one: dict, seat: object) -> Iterator[bytes]:
        """图已经压过，原样装进去。一次只读一张，读一张发一张。重名的加编号。"""
        pipe, used, host = Pipe(), set(), self.book.kit.host
        try:
            with zipfile.ZipFile(pipe, "w") as z:
                for f in one["files"]:
                    with host.session() as db:
                        body = db.scalar(select(t.c.body).where(t.c.id == f["id"]))
                    if body is None:  # 正好被站长删了
                        continue
                    name = f["name"] if f["name"] not in used else f"{f['id']}-{f['name']}"
                    used.add(name)
                    z.writestr(name, body)
                    yield pipe.take()
            yield pipe.take()
        finally:
            with self.lock:
                self.zips.pop(seat, None)

    # ---------- 用订单号打开 ----------
    def find(self, db, who: str, text: str) -> str:
        """订单号换成页面的那串字。没有的、写错的说法一样。会提交。"""
        if not self.book.cards.links.on:
            raise Refuse(T("page.none"), 404)
        if not self.tries.ok(who):
            raise Refuse(T("find.many"), 429)
        number = re.sub(r"\s", "", text)
        if not re.fullmatch(r"\d{20,40}", number, re.ASCII) or not moment(number):
            raise Refuse(LOST, 404)
        with self.book.alone(20):
            tag = self.book.vault.tag("sponsor.order", number)
            if not (row := self._by(db, tag)):
                self.book.kit.host.release(db)
                try:
                    order = self.book.afdian.order(number)
                except Trouble:
                    raise Refuse(T("find.later"), 503) from None
                if not order:
                    raise Refuse(LOST, 404)
                # 平台已经发过一条的，就用那条，两边是同一页
                key = (self.book.cards.links.match([order]) or {}).get(number, "")
                self.book.cards.open(db, tag, order, key if key and self.book.cards.links.take(db, key) else "")
                row = self._by(db, tag)
            if row.state == "gone":
                raise Refuse(LOST, 404)
            if row.state == "hand":  # 他自己打开了，不用站长再发
                self.book.cards.done(db, row.id)
            db.commit()
            return row.key

    @staticmethod
    def _by(db, tag: str):
        return db.execute(select(cards.c.id, cards.c.key, cards.c.state).where(cards.c.tag == tag)).first()
