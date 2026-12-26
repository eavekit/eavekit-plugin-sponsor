"""感谢卡：认出该送的，画出来放在猜不到的地址，把链接私信给对方。

一笔只送一张。发之前先记成“不知道收到没有”，听到爱发电说好才改成“发了”，所以中途断了也不会自己再发一遍。"""
import logging
import re
import secrets
import time

from eavekit import Refuse
from sqlalchemy import func, insert, select, update

from . import card, names
from .afdian import Order, Refused, Trouble
from .store import cards as t

log = logging.getLogger("eavekit.sponsor")
NAME, WHO = "sponsor.card", "sponsor.who"  # 加密的用途，定了不能改
STUCK = ("wait", "unsure", "failed")
HELD = "可能发过了，先核对再点"
RECENT = 20
ONCE = 20  # 一次最多发几张
NOBODY = "路过的人"
FREE = "0.00"  # 测试发的，金额写成这样。真赞助没有 0 元的
TRY = 600_000  # 测试用的那张卡，地址多久换一次，毫秒


def now_ms() -> int:
    return int(time.time() * 1000)


class Cards:
    t = t

    def __init__(self, book):
        self.book = book

    def home(self) -> str:
        """卡片网址里随机字前面的那段，没写对是空的。只写域名的，后面接插件自己的路径；写了路径的照用，要网关转过来。"""
        at = self.book.conf("card_at").strip().rstrip("/")
        if not (hit := re.fullmatch(r"https://[\w.-]+(?::\d+)?((?:/[\w.~-]+)*)", at, re.ASCII)):
            return ""
        return at if hit[1] else f"{at}/sponsor/card"

    def link(self, key: str) -> str:
        return f"{self.home()}/{key}.png"

    def _samples(self) -> list[str]:
        """测试连接用的地址，算出来的，不存。刚换掉的那个也还认。"""
        turn = now_ms() // TRY
        return [self.book.vault.tag("sponsor.sample", str(x))[:22] for x in (turn, turn - 1)]

    def sample(self) -> str:
        return self.link(self._samples()[0])

    def words(self, key: str) -> str:
        return f"{self.book.conf('card_words').strip()}\n{self.link(key)}"

    def due(self, x: Order) -> bool:
        return self.book.on("card", x.day) and x.each >= self.book.conf("card_from")

    # ---------- 收 ----------
    def keep(self, db, fresh: list[Order], nicks: dict[str, str], floor: int) -> None:
        """名字没有疑问的排着发，别的等人看。写了“不公开”的照送：卡只给本人看。"""
        rows = {self.book.tag(x): x for x in fresh if self.due(x)}
        seen = set(db.scalars(select(t.c.tag).where(t.c.tag.in_(rows))))
        for tag, x in rows.items():
            if tag in seen:
                continue
            name = card.tidy(self.book._said(x.note) or nicks.get(x.who, ""))
            held = HELD if x.at < floor else ""
            self._put(db, tag, x.day, x.amount, name, x.who, "wait" if held or self.refused(name) or self.doubted(name) or not x.who else "ready", held)

    def hold(self, db) -> None:
        """排着的都停下等人看。"""
        db.execute(update(t).where(t.c.state == "ready").values(state="wait", why=HELD))

    def _put(self, db, tag: str, day: str, amount: str, name: str, who: str, state: str, why: str = "") -> int:
        seal = self.book.vault.seal
        return db.execute(insert(t).values(tag=tag, key=secrets.token_urlsafe(16), day=day, amount=amount, name=seal(NAME, name[:100]), who=seal(WHO, who) if who else None,
                                           state=state, why=why, at=now_ms())).inserted_primary_key[0]

    @staticmethod
    def refused(name: str) -> str:
        """画不了的原因。"""
        if why := names.refused(name):
            return why
        if odd := card.lacks(name):
            return f"感谢卡字体不支持：{odd[:5]}"
        return "" if card.fits(name) else "名称过长，无法显示在感谢卡上"

    def doubted(self, name: str) -> bool:
        return bool(names.doubts(name, self.book.conf("words"), set(), self.book.conf("hide")))

    # ---------- 发 ----------
    def send_all(self, db) -> None:
        """把排着的发出去。有一张没成就先停，免得接口坏了还一直敲。"""
        if not self.book.conf("card").strip():
            return
        for cid in db.scalars(select(t.c.id).where(t.c.state == "ready").order_by(t.c.id).limit(ONCE)).all():
            if self._send(db, cid) != "sent":
                return

    def _send(self, db, cid: int) -> str:
        """发一张，要先占着 book.alone。会提交。"""
        row = db.execute(select(t).where(t.c.id == cid, t.c.state == "ready").with_for_update()).first()
        if not row:
            return ""
        try:
            who = self.book.vault.open(WHO, row.who)
        except ValueError:
            return self._end(db, cid, "failed", "对方的编号解不开")
        self._end(db, cid, "unsure", "发到一半断了")
        self.book.kit.host.release(db)
        try:
            self.book.afdian.tell(who, self.words(row.key))
        except Refused as e:
            log.warning("第 %s 张感谢卡没发成：%s", cid, e)
            return self._end(db, cid, "failed", str(e), e.said)
        except Trouble as e:
            log.warning("第 %s 张感谢卡不知道发没发成：%s", cid, e)
            return self._end(db, cid, "unsure", str(e))
        return self._end(db, cid, "sent")

    @staticmethod
    def _end(db, cid: int, state: str, why: str = "", said: str = "") -> str:
        """记下结果。正发着被撤掉的，撤掉说了算。"""
        db.execute(update(t).where(t.c.id == cid, t.c.state != "gone").values(state=state, why=why[:60], said=said or None, at=now_ms(),
                                                                                   **({"who": None} if state == "sent" else {})))
        db.commit()
        return state

    def _hold(self, db, cid: int, *states: str):
        row = db.execute(select(t).where(t.c.id == cid).with_for_update()).first()
        if not row or row.state not in states:
            raise Refuse("此感谢卡已处理，请刷新", 409)
        return row

    def _able(self) -> None:
        if why := self.book.missing() or ("" if self.home() else "请先在设置中填写“感谢卡地址前缀”"):
            raise Refuse(why, 422)

    def _now(self, db, cid: int) -> None:
        state = self._send(db, cid)
        if state != "sent":
            row = db.execute(select(t.c.why, t.c.said).where(t.c.id == cid)).one()
            why = f"{row.why}。爱发电的说明：{row.said}" if row.said else row.why
            raise Refuse(f"发送失败：{why}" if state == "failed" else f"发送结果未知：{why}", 502)

    def send(self, db, cid: int, name: str) -> None:
        """站长点的：换个名字，或者再发一次。会提交。"""
        self._able()
        with self.book.alone():
            row, name = self._hold(db, cid, "ready", *STUCK), card.tidy(name)
            if why := self.refused(name):
                raise Refuse(why, 422)
            if not row.who:
                raise Refuse("爱发电没给对方的编号，只能你自己发", 422)
            db.execute(update(t).where(t.c.id == cid).values(name=self.book.vault.seal(NAME, name), state="ready"))
            db.commit()
            self._now(db, cid)

    def trial(self, db) -> None:
        """给站长自己的爱发电账号发一张，看接口通不通。会提交。"""
        self._able()
        with self.book.alone():
            tag = self.book.vault.tag("sponsor.card", secrets.token_hex(16))
            cid = self._put(db, tag, self._today(), FREE, NOBODY, self.book.conf("user").strip(), "ready")
            db.commit()
            self._now(db, cid)

    def done(self, db, cid: int) -> None:
        """站长自己发过了。"""
        self._hold(db, cid, "ready", *STUCK)
        db.execute(update(t).where(t.c.id == cid).values(state="sent", why="", said=None, who=None, at=now_ms()))

    def drop(self, db, cid: int) -> None:
        """撤掉：地址打不开，名字也不留。"""
        self._hold(db, cid, "ready", "sent", *STUCK)
        db.execute(update(t).where(t.c.id == cid).values(state="gone", why="", said=None, who=None, name=None, at=now_ms()))

    # ---------- 看 ----------
    def _today(self) -> str:
        return self.book.kit.host.now().strftime("%Y-%m-%d")

    def preview(self, name: str, by: str) -> bytes:
        """照寄出去的那样画一张，不存也不发。"""
        name = card.tidy(name)
        if why := self.refused(name):
            raise Refuse(why, 422)
        return card.draw(name, self._today(), by)

    def picture(self, db, key: str) -> bytes:
        if not re.fullmatch(r"[\w-]{22}", key, re.ASCII):
            raise Refuse("感谢卡不存在", 404)
        if key in self._samples():
            return card.draw(NOBODY, self._today(), self.book.conf("card_by"))
        row = db.execute(select(t.c.name, t.c.day, t.c.state).where(t.c.key == key)).first()
        if not row or row.state in ("wait", "gone"):
            raise Refuse("感谢卡不存在", 404)
        try:
            return card.draw(self.book.vault.open(NAME, row.name), row.day, self.book.conf("card_by"))
        except ValueError:
            raise Refuse("感谢卡不存在", 404) from None

    def look(self, db) -> list[dict]:
        """没发出去的全列，发了的列最近几张。"""
        open_ = db.execute(select(t).where(t.c.state.in_(("ready", *STUCK))).order_by(t.c.id.desc())).all()
        sent = db.execute(select(t).where(t.c.state == "sent").order_by(t.c.at.desc(), t.c.id.desc()).limit(RECENT)).all()
        out = []
        for row in (*open_, *sent):
            try:
                name = self.book.vault.open(NAME, row.name)
            except ValueError:
                name = ""
            out.append({"id": row.id, "name": name, "day": row.day, "amount": row.amount, "test": row.amount == FREE, "state": row.state,
                        "said": row.said or "", "why": "；".join(filter(None, (row.why, self.refused(name)))),
                        "link": self.link(row.key) if row.state != "wait" and self.home() else "", "words": self.words(row.key) if self.home() else ""})
        return out

    def stuck(self, db) -> int:
        """有几张要站长处理，测试发的不算。"""
        return db.scalar(select(func.count()).select_from(t).where(t.c.state.in_(STUCK), t.c.amount != FREE))
