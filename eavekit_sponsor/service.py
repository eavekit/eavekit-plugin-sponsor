"""收赞助、加进名单、撤下来。除了 run，都不提交，由调用的一方提交。感谢卡在 cards.py。"""
import logging
import re
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256

from eavekit import Refuse
from sqlalchemy import func, insert, select, update

from . import names, people
from .afdian import Afdian, Order, Trouble
from .cards import CARD, Cards
from .gifts import LAMP, NAMED, Gifts
from .store import orders as t
from .store import pulse
from .text import T
from .told import HIDE, SAID
from .told import NICK as USE_NICK
from .told import told as note_for

log = logging.getLogger("eavekit.sponsor")
WAY = "爱发电"  # i18n: 写进名单文件的值
USE, NICK = "sponsor.note", "sponsor.nick"  # 加密的用途，定了不能改
MANY = 6  # 连着几次没查成就提醒，大约一小时
GAP, LATE = 30 * 60_000, 2 * 3600_000  # 断了多久就当成退回过备份；下单后最多过多久付款
HELD = T("doubt.held")
RECENT = 20  # 处理过的最多列几条


def now_ms() -> int:
    return int(time.time() * 1000)


def is_day(day: str) -> bool:
    try:
        return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", day, re.ASCII) and datetime.strptime(day, "%Y-%m-%d"))
    except ValueError:
        return False


class Book:
    def __init__(self, kit):
        self.kit, self._one, self.cards = kit, threading.Lock(), Cards(self)
        self.gifts = Gifts(self)
        self.met = False  # 启动后查过没有
        self.last, self.failed, self.why = 0, 0, ""  # 上次查成是什么时候，连着几次没成，为什么

    is_day = staticmethod(is_day)

    @staticmethod
    def now() -> int:
        return now_ms()

    def conf(self, key: str):
        return self.kit.host.setting(f"sponsor_{key}")

    @property
    def vault(self):
        return self.kit.service("vault")

    @property
    def content(self):
        found = self.kit.service("content")
        if not (found and found.on):
            raise Refuse(T("repo.first"), 503)
        return found

    def missing(self) -> str:
        """还差什么没填，都齐了是空的。"""
        lacks = [name for key, name in (("user", "user_id"), ("token", "Token"), ("since", T("set.since"))) if not self.conf(key).strip()]
        if lacks:
            return T("lacks", names=lacks)
        for key, name in (("since", T("set.since")), ("card", T("set.card"))):
            if (day := self.conf(key).strip()) and not is_day(day):
                return T("bad.day", name=name)
        if (self.conf("card").strip() or self.cards.links.on) and not self.cards.home():
            return T("bad.at")
        if self.cards.links.wrong():
            return T("links.wrong")
        if (self.conf("card").strip() or self.cards.links.on) and self.gifts.wrong():
            return T("bad.tiers", card=CARD)
        return "" if self.conf("api").startswith("https://") else T("bad.api")

    # ---------- 查 ----------
    def on(self, key: str, day: str) -> bool:
        """感谢卡从写好的那天起才管用。看不出日期的不算。"""
        start = self.conf(key).strip()
        return bool(start and day) and day >= start

    @property
    def afdian(self) -> Afdian:
        return Afdian(self.conf("api"), self.conf("user").strip(), self.conf("token").strip())

    def fetch(self) -> list[Order]:
        """连爱发电，不碰数据库。只要起始那天以后的。看不出日期的也留着，给人看。"""
        since = self.conf("since").strip()
        got = self.afdian.orders(lambda x: bool(x.day) and x.day < since)
        return [x for x in got if not x.day or x.day >= since]

    def blank(self, x: Order, rule: tuple[str, int]) -> bool:
        """没写名字的要不要也收。rule 是开始查的时候读好的，查到一半改了设置也不变。后一个数是现在这种算法从什么时候起：那以前的人没看过现在的说明，按不公开算。"""
        return rule[0] != HIDE and x.at >= rule[1] > 0

    def fresh(self, db, found: list[Order], rule: tuple[str, int]) -> list[Order]:
        """没见过、又用得上的，早的在前。"""
        tagged = {self.tag(x): x for x in reversed(found) if x.note or self.blank(x, rule) or self.cards.due(x)}
        seen, sent = (set(db.scalars(select(c.tag).where(c.tag.in_(tagged)))) for c in (t.c, self.cards.t.c))
        return [x for tag, x in tagged.items() if ((x.note or self.blank(x, rule)) and tag not in seen) or (self.cards.due(x) and tag not in sent)]

    def tag(self, x: Order) -> str:
        return self.vault.tag("sponsor.order", x.number)

    def keep(self, db, fresh: list[Order], nicks: dict[str, str], floor: int, rule: tuple[str, int], sent: dict[str, str] | None) -> int:
        """收进来，返回几条。floor 以前下的单不自动处理。"""
        seen = set(db.scalars(select(t.c.tag).where(t.c.tag.in_([self.tag(x) for x in fresh]))))
        rows = []
        for x in fresh:
            if (tag := self.tag(x)) in seen or not (x.note or self.blank(x, rule)):
                continue
            quiet = names.closed(x.note, self.conf("hide"))
            nick = nicks.get(x.who, "")
            rows.append({"tag": tag, "day": x.day, "amount": x.amount, "state": "skipped" if quiet else "wait", "held": int(x.at < floor), "at": now_ms(),
                         "lantern": int(self.cards.links.on and self.gifts.enough(x.each, LAMP)),
                         "who": self.vault.tag("sponsor.who", x.who) if x.who else None,
                         "note": self.vault.seal(USE, x.note[:1000]) if x.note and not quiet else None,
                         "nick": self.vault.seal(NICK, nick) if nick and self.blank(x, rule) and not quiet else None})
        if rows:
            db.execute(insert(t), rows)
        self.cards.keep(db, fresh, nicks, floor, sent)
        return len(rows)

    @contextmanager
    def alone(self, wait: float = 0):
        """连爱发电的事一次只做一件，免得同一张卡发两遍。wait 是正忙时最多等几秒。"""
        if not self._one.acquire(wait > 0, wait if wait > 0 else -1):
            raise Refuse(T("busy"), 409)
        try:
            yield
        finally:
            self._one.release()

    def run(self, db) -> int:
        """查一次，收进来，该自动加的加上，该发的卡发出去。连爱发电时不占数据库连接。"""
        if why := self.missing():
            raise Refuse(why, 422)
        with self.alone():
            floor, rule = self._floor(db)
            self.kit.host.release(db)
            try:
                found = self.fetch()
                fresh = self.fresh(db, found, rule)
                self.kit.host.release(db)
                nicks = self.afdian.nicks({x.who for x in fresh if x.who and not self._said(x.note) and (self.blank(x, rule) or self.cards.due(x) and not self.cards.links.on)})
                late = self.cards.late(db, found)
                self.kit.host.release(db)
                sent = self.cards.links.match([*fresh, *late.values()])
            except Trouble as e:
                self.failed, self.why = self.failed + 1, e.whole
                log.warning("没查成爱发电，第 %s 次：%s", self.failed, e)
                raise Refuse(e.whole, 502) from None
            many = self.keep(db, fresh, nicks, floor, rule, sent)
            self.cards.join(db, late, sent)
            db.execute(update(pulse).values(done=now_ms()))
            db.commit()
            self.last, self.failed, self.why = now_ms(), 0, ""
            if self.conf("auto"):
                self._auto(db)
            self.cards.send_all(db)
            return many

    def _floor(self, db) -> tuple[int, tuple[str, int]]:
        """头一个数以前下的单不自动处理。后面是留空怎么算，和从什么时候起这么算。会提交。

        退回旧备份以后，后来办过的事库里都不记得；换了主密钥，订单的指纹全变，老订单都像新的。这两样都要重启，所以启动后第一次查、断了一阵、对不上记号时，
        把这一刻以前的，连同库里正排着的，全交给人看。宁可多问，不能重发私信，也不能把撤下的人放回去。"""
        now, mark = now_ms(), self.vault.tag("sponsor.key", "same")
        old = db.execute(select(pulse)).first()
        if self.met and old and old.mark == mark and -GAP < now - old.beat < GAP:
            db.execute(update(pulse).values(beat=now))
            floor = max(old.floor, old.done - LATE)
        else:
            floor = sys.maxsize  # 这次查到的都是这一刻以前的
            db.execute(update(pulse).values(beat=now, floor=now, mark=mark) if old else insert(pulse).values(id=1, beat=now, done=0, floor=now, mark=mark))
            db.execute(update(t).where(t.c.state == "wait").values(held=1))
            self.cards.hold(db)
        rule = self.conf("blank")
        since = old.since if old and old.blank == rule else now
        db.execute(update(pulse).values(blank=rule, since=since))
        if rule == HIDE:  # 换成不公开的，之前收进来的昵称也不留
            db.execute(update(t).where(t.c.state == "wait", t.c.note.is_(None)).values(state="skipped", nick=None, at=now))
            db.execute(update(t).where(t.c.state == "wait").values(nick=None))
        db.commit()
        self.met = True
        return floor, (rule, since)

    def _said(self, note: str) -> str:
        """留言里写明的名字。写的是“匿名”这类的不算。"""
        name = names.picked(note)
        return "" if names.hides(name, self.conf("hide")) else name

    def propose(self, db, row, taken: set[str]) -> dict:
        """名单上该写什么，要人留意什么。doubts 空着、name 又有的，才能自动加。"""
        note, rule = self._open(USE, row.note), self.conf("blank")
        nick = "" if rule == HIDE else self._open(NICK, row.nick)
        said = self._said(note)
        name, doubts = said or nick, []
        if name:
            again = row.who and db.scalar(select(t.c.id).where(t.c.who == row.who, t.c.state == "added", t.c.name == names.tidy(name)).limit(1))
            doubts = names.doubts(name, self.conf("words"), taken - {names.tidy(name)} if again else taken, self.conf("hide"))
        # 换成用昵称之前收进来的，那时的说明没这么写，也等人点。刚换、还没查过的，pulse 里记的是旧的
        was = db.execute(select(pulse.c.blank, pulse.c.since)).first()
        if name and not said and not (was and was.blank == rule == USE_NICK and row.at >= was.since):
            doubts.append(T("doubt.nick"))
        if name and names.more(note):
            doubts.append(T("doubt.more"))
        if row.held:
            doubts.append(HELD)
        return {"note": note, "nick": nick, "name": names.tidy(name), "doubts": doubts}

    def _auto(self, db) -> None:
        """没有疑问的直接加，别的留着等人看。有一条解不开就跳过它；名单写不进去就先停，下次再来。"""
        for row in db.execute(select(t).where(t.c.state == "wait").order_by(t.c.id)).all():
            try:
                taken = self.taken(db)
                try:
                    got = self.propose(db, row, taken)
                except ValueError:
                    log.warning("第 %s 条的留言解不开，跳过", row.id)
                    continue
                if row.day and got["name"] and not got["doubts"]:
                    self.add(db, row.id, got["name"])
                    self.kit.host.audit(db, None, "sponsor.auto", str(row.id))
                    db.commit()
            except Refuse as e:
                db.rollback()
                log.warning("没能自动加进名单：%s", e.why)
                return

    # ---------- 名单 ----------
    def _file(self, db) -> tuple[str, str, str]:
        """名单文件的位置、内容和版本。"""
        path = self.conf("file").strip()
        got = self.content.read(db, path)
        if got is None:
            raise Refuse(T("file.none", path=path), 422)
        try:
            return path, got.decode("utf-8"), sha256(got).hexdigest()[:16]
        except UnicodeDecodeError:
            raise Refuse(T("file.utf8", path=path), 422) from None

    def taken(self, db) -> set[str]:
        return {x["name"] for x in people.people(self._file(db)[1]) if isinstance(x.get("name"), str)}

    def _write(self, db, change, row: dict, said: str) -> None:
        path, text, mark = self._file(db)
        self.content.write(db, {path: change(text, row).encode()}, {path: mark}, said)

    def _open(self, use: str, sealed: str | None) -> str:
        """解不开时抛 ValueError。"""
        return self.vault.open(use, sealed) if sealed else ""

    @staticmethod
    def _as_row(row) -> dict:
        return {"name": row.name, "date": row.day, **({"amount": row.amount} if row.amount else {}), "way": WAY}

    @staticmethod
    def _lit(row, amount) -> dict:
        """名单里的灯笼记号。不公开金额的不带，不然看得出是哪一档。撤下来时不看它，站长可能改过。"""
        return {"lantern": "true"} if row.lantern and amount else {}

    @staticmethod
    def _hold(db, oid: int, state: str):
        row = db.execute(select(t).where(t.c.id == oid).with_for_update()).first()
        if not row or row.state != state:
            raise Refuse(T("handled"), 409)
        return row

    def add(self, db, oid: int, name: str, amount: bool = True) -> None:
        """amount 是 False 时不写金额。"""
        row, name = self._hold(db, oid, "wait"), names.tidy(name)
        if why := names.refused(name):
            raise Refuse(why, 422)
        # 订单号看不出日期的，写收到的那天
        day = row.day or self.kit.host.now().strftime("%Y-%m-%d")
        self._write(db, people.add, {"name": name, "date": day, **({"amount": row.amount} if amount else {}), "way": WAY, **self._lit(row, amount)}, T("msg.add"))
        db.execute(update(t).where(t.c.id == oid).values(state="added", name=name, day=day, amount=row.amount if amount else "", note=None, nick=None, at=now_ms()))

    def again(self, db, oid: int) -> None:
        """加过、又在别处没了的，照原样再加一次。例如在发布队列里撤掉了那一件。"""
        row = self._as_row(it := self._hold(db, oid, "added"))
        if people.find(self._file(db)[1], row) >= 0:
            raise Refuse(T("there"), 409)
        self._write(db, people.add, {**row, **self._lit(it, it.amount)}, T("msg.add"))

    def skip(self, db, oid: int) -> None:
        self._hold(db, oid, "wait")
        db.execute(update(t).where(t.c.id == oid).values(state="skipped", note=None, nick=None, at=now_ms()))

    def take_down(self, db, oid: int) -> None:
        """从名单里撤下来，名字也不留。"""
        row = self._hold(db, oid, "added")
        self._write(db, people.remove, self._as_row(row), T("msg.remove"))
        db.execute(update(t).where(t.c.id == oid).values(state="skipped", name=None, at=now_ms()))

    # ---------- 给站长看的 ----------
    def waiting(self, db, taken: set[str]) -> list[dict]:
        out = []
        for row in db.execute(select(t).where(t.c.state == "wait").order_by(t.c.id.desc())):
            try:
                got = self.propose(db, row, taken)
            except ValueError:
                got = {"note": "", "nick": "", "name": "", "doubts": [T("doubt.sealed")]}
            out.append({"id": row.id, "day": row.day, "amount": row.amount, **got, "name": got["name"][:100]})
        return out

    def many(self, db) -> int:
        """有几笔等着看。"""
        return db.scalar(select(func.count()).select_from(t).where(t.c.state == "wait"))

    def added(self, db, text: str) -> list[dict]:
        """最近加的。on 是还在不在名单里，在别处删了的不能再撤。"""
        rows = db.execute(select(t).where(t.c.state == "added").order_by(t.c.at.desc(), t.c.id.desc()).limit(RECENT)).all()
        return [{"id": r.id, "name": r.name, "day": r.day, "amount": r.amount, "on": people.find(text, self._as_row(r)) >= 0} for r in rows]

    def look(self, db) -> dict:
        """整页要的。名单读不到时照样列出等着的，说清为什么。"""
        text, why = "", ""
        try:
            text = self._file(db)[1]
            taken = {x["name"] for x in people.people(text) if isinstance(x.get("name"), str)}
        except Refuse as e:
            text, taken, why = "", set(), e.why
        links = self.cards.links
        return {"missing": self.missing(), "auto": self.conf("auto"), "blank": SAID.get(self.conf("blank"), self.conf("blank")),
                "told": note_for(self.conf("blank"), self.conf("hide")),
                "card": self.conf("card").strip(), "by": self.conf("card_by").strip()[:40], "last": self.last, "error": self.why, "list_error": why,
                "plans": links.look(db), "plan_wrong": links.wrong(), "fill": self.conf("card_fill"),
                "tiers": [T("tier", least=least, name=NAMED.get(name, name)) for least, name in self.gifts.tiers()],
                "halt": links.halted(db), "reply_error": links.why, "gifts": self.gifts.look(db),
                "find": self.cards.page("find") if links.on and self.cards.home() else "",
                "waiting": self.waiting(db, taken), "added": self.added(db, text), "cards": self.cards.look(db)}

    def troubles(self, db) -> dict[str, str]:
        links, out = self.cards.links, {}
        if self.failed >= MANY:
            out["sponsor afdian"] = T("trouble.afdian", why=self.why)
        if n := self.cards.stuck(db):
            out["sponsor cards"] = T("trouble.cards", n=n)
        if not links.on:
            return out
        if low := links.low(db):
            out["sponsor links"] = T("trouble.links", n=len(low))
        if links.halted(db)["why"]:
            out["sponsor fill"] = T("trouble.fill")
        if links.why:
            out["sponsor replies"] = T("trouble.replies", why=links.why)
        return out
