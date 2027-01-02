"""用爱发电方案的自动随机回复送谢礼页：先把一批空链接放进方案，付款时平台发一条给对方，再按订单号查是哪条，写上名字。

接口照 https://afdian.com/p/9c65d9cc617011ed81c352540025c377 写的。往方案里只追加，从不覆盖，也不碰固定的自动回复。"""
import logging
import re
import secrets
from hashlib import sha256

from eavekit import Refuse
from eavekit.i18n import again, told
from sqlalchemy import delete, func, insert, select, update

from .afdian import Order, Refused, Trouble
from .store import cards, pulse
from .store import links as t
from .text import T

log = logging.getLogger("eavekit.sponsor")
BATCH, LOW, MOST = 20, 5, 200  # 一次补几条，少于几条提醒，一个方案没用的最多攒几条
MANY, SOLD = 3, 3  # 连着几次被拒绝就停下；补充的那几秒里最多当成卖掉几条
SOON = 30 * 60_000  # 付款多久还查不到回复，就当作没有
KEY = re.compile(r"/([\w-]{22})(?![\w-])", re.ASCII)
PLAN = re.compile(r"(?:.*[?&]plan_id=)?([0-9a-f]{32})(?:[&#].*)?", re.ASCII)
BEFORE = "sponsor.before"  # 加密的用途，定了不能改


def plan_of(text: str) -> str:
    """方案的编号。以前存的是整条赞助链接，也认；认不出是空的。"""
    return hit[1] if (hit := PLAN.fullmatch(text.strip())) else ""


class Links:
    def __init__(self, book):
        self.book = book
        self.why, self.names = "", {}  # 上次没查成自动回复的原因；读方案时看到的名字
        self.refused = 0  # 追加连着被拒绝了几次

    @property
    def on(self) -> bool:
        return bool(self.book.conf("card_plan"))

    @property
    def plans(self) -> list[str]:
        """认得出的方案，照设置里的次序。"""
        return list(dict.fromkeys(filter(None, map(plan_of, self.book.conf("card_plan") or ()))))

    def wrong(self) -> list[str]:
        """设置里认不出的那几项。"""
        return list(dict.fromkeys(x for x in self.book.conf("card_plan") or () if not plan_of(x)))

    # ---------- 链接里的那串字 ----------
    def _mark(self, start: str) -> str:
        return sha256(self.book.vault.tag("sponsor.link", start).encode()).hexdigest()[:10]

    def _new(self) -> str:
        """前 12 个字随机，后 10 个字是记号。退回旧备份以后，表里没有的也认得出是自己发出去的。"""
        start = secrets.token_urlsafe(9)
        return start + self._mark(start)

    def ours(self, db, key: str) -> bool:
        return secrets.compare_digest(self._mark(key[:12]), key[12:]) or db.scalar(select(t.c.key).where(t.c.key == key)) is not None

    # ---------- 放进方案 ----------
    def left(self, db, plan: str) -> int:
        """还有几条没用。查过一次、方案里没有的不算。"""
        return db.scalar(select(func.count()).select_from(t).where(t.c.plan == plan, t.c.placed >= 0, t.c.card.is_(None)))

    def look(self, db) -> list[dict]:
        """每个方案还剩几条，不连爱发电。"""
        return [{"id": x, "name": self.names.get(x, ""), "left": self.left(db, x)} for x in self.plans]

    def low(self, db) -> list[str]:
        return [x for x in self.plans if self.left(db, x) < LOW]

    def able(self, plan: str = "") -> None:
        user, token = self.book.conf("user").strip(), self.book.conf("token").strip()
        for bad, why in ((not self.on, T("links.on")), (self.wrong(), T("links.wrong")),
                         (not self.book.cards.home(), T("card.home")), (not (user and token), T("links.account")),
                         (plan and plan not in self.plans, T("links.plan"))):
            if bad:
                raise Refuse(why, 422)

    def make(self, db, plan: str) -> list[str]:
        """新做一批，给出整条链接。每次都是新的，免得同一条被贴两遍，发给两个人。"""
        self.able(plan)
        if self.left(db, plan) + BATCH > MOST:
            raise Refuse(T("links.many", n=MOST), 409)
        keys = [self._new() for _ in range(BATCH)]
        db.execute(insert(t), [{"key": k, "plan": plan, "placed": 0, "at": self.book.now()} for k in keys])
        return [self.book.cards.page(k) for k in keys]

    def _read(self, plan: str) -> dict:
        try:
            got = self.book.afdian.plan(plan)
        except Trouble as e:
            raise Refuse(T("links.read", why=e.whole), 502) from None
        self.names[plan] = got["name"][:60]
        return got

    def _seen(self, db, plan: str, got: dict) -> dict:
        """照方案里真有的，记下哪些放进去了。会提交。"""
        lines = [x.strip() for x in got["random"].splitlines() if x.strip()]
        there = {k for x in lines for k in KEY.findall(x)}
        mine = set(db.scalars(select(t.c.key).where(t.c.plan == plan)))
        for keys, placed in ((mine & there, 1), (mine - there, -1)):
            if keys:
                db.execute(update(t).where(t.c.key.in_(keys)).values(placed=placed))
        db.commit()
        return {"id": plan, "name": self.names[plan], "left": self.left(db, plan), "others": sum(not any(self.ours(db, k) for k in KEY.findall(x)) for x in lines),
                "used": db.scalar(select(func.count()).select_from(cards).where(cards.c.key.in_(there))) if there else 0, "twice": len(lines) - len(set(lines))}

    def check(self, db, settled: bool = True) -> list[dict]:
        """读一遍每个方案里现在有什么，不改方案。settled 是站长看过了，自动补充可以接着来。会提交。"""
        self.able()
        self.book.kit.host.release(db)
        got = [self._seen(db, x, self._read(x)) for x in self.plans]
        if settled:
            self._halt(db)
        return got

    def fill(self, db, plan: str) -> dict:
        """往方案里追加一批。先读，读不到就不写；写完再读，原来的都在、新的也都在才算成。会提交。

        没成的记下来，自动补充跟着停，等站长看过。站长自己写的那几行也留着，好粘回去。我们的链接不留：可能刚发给了人，粘回去会发给第二个人，缺了再补就行。"""
        self.able(plan)
        with self.book.alone():
            self.book.kit.host.release(db)
            before = self._read(plan)
            new = self.make(db, plan)
            db.commit()
            old = {x.strip() for x in before["random"].splitlines() if x.strip()}
            mine = {x for x in old if any(self.ours(db, k) for k in KEY.findall(x))}
            kept = "\n".join(x for x in before["random"].splitlines() if x.strip() not in mine).strip()
            self.book.kit.host.release(db)
            keys, wrong = [KEY.findall(x)[0] for x in new], ""
            try:
                self.book.afdian.append(plan, new)
            except Refused as e:  # 肯定没写进去
                db.execute(delete(t).where(t.c.key.in_(keys)))
                db.commit()
                self.refused += 1
                if self.refused >= MANY:
                    self._halt(db, T("halt.refused", n=self.refused, why=e.whole))
                raise Refuse(T("links.failed", why=e.whole), 502) from None
            except Trouble as e:  # 可能写进去了，读一遍才知道
                wrong = e.whole
            try:
                after = self.book.afdian.plan(plan)
            except Trouble as e:
                self._halt(db, T("halt.unsure", why=wrong or e.whole), kept)
                return {"done": False, "left": self.left(db, plan)}
            self.refused = 0
            now = {x.strip() for x in after["random"].splitlines()}
            lost = {*new, *old} - now  # 少了一两条自己的链接，是这几秒里正好有人付款
            got, same = self._seen(db, plan, after), after["reply"] == before["reply"]
            if done := same and lost <= {*mine, *new} and len(lost) <= SOLD:
                self._halt(db)
            elif now.isdisjoint(new) and now >= old and same:
                self._halt(db, T("halt.lost"))
            else:
                log.warning("往爱发电方案里追加链接以后，内容和预期不一样")
                self._halt(db, T("halt.odd.kept") if kept else T("halt.odd"), kept)
            return {"done": done, "left": got["left"]}

    def _halt(self, db, why: str = "", before: str = "") -> None:
        """记下没成的原因和方案原来的内容，空的就是没事了。会提交。"""
        some = {"halt": why[:200] or None, "halted": told(why), "before": self.book.vault.seal(BEFORE, before) if before else None}
        if not db.execute(update(pulse).values(**some)).rowcount and why:  # 还一次都没查过
            db.execute(insert(pulse).values(id=1, beat=0, done=0, floor=self.book.now(), mark="", **some))
        db.commit()

    def halted(self, db) -> dict:
        """上次追加没成的原因，和追加前的内容。都好就是空的。"""
        row = db.execute(select(pulse.c.halt, pulse.c.halted, pulse.c.before)).first()
        if not row or not row.halt:
            return {"why": "", "before": ""}
        why = again(row.halt, row.halted)
        try:
            return {"why": why, "before": self.book.vault.open(BEFORE, row.before) if row.before else ""}
        except ValueError:
            return {"why": why, "before": ""}

    def tend(self, db) -> None:
        """打开了自动补充的，快用完就补一批，每次都留操作记录。上次没成的先停着，等站长看过。会提交。"""
        if not (self.on and self.book.conf("card_fill")) or self.wrong():
            return
        for plan in self.low(db):
            if self.halted(db)["why"]:
                return
            host = self.book.kit.host
            host.audit(db, None, "sponsor.links.auto", self.names.get(plan) or plan)
            db.commit()
            self.fill(db, plan)

    # ---------- 对上订单 ----------
    def match(self, orders: list[Order]) -> dict[str, str] | None:
        """每单发的是哪条，订单号对着链接里的那串字。查到了却不是我们的链接是空的，没有回复的不在里面，没查成是 None。连爱发电，不碰数据库。"""
        plans = self.plans
        mine = [x.number for x in orders if x.plan in plans]
        try:
            got = self.book.afdian.replies(mine) if mine else {}
        except Trouble as e:  # 这一样坏了不能耽误名单
            log.warning("没查成自动回复：%s", e)
            self.why = e.whole
            return None
        self.why = ""
        return {number: (KEY.findall(text) or [""])[0] for number, text in got.items()}

    def take(self, db, key: str) -> bool:
        """这条归这一单。已经归了别人是假。"""
        if not self._free(db, key):
            return False
        db.execute(delete(t).where(t.c.key == key))
        return True

    def _free(self, db, key: str) -> bool:
        return self.ours(db, key) and not self.owner(db, key) and not db.scalar(select(cards.c.id).where(cards.c.key == key))

    def owner(self, db, key: str) -> int | None:
        """这条指到了谁已有的那一页，没有是 None。"""
        return db.scalar(select(t.c.card).where(t.c.key == key))

    def join(self, db, key: str, plan: str, card: int) -> bool:
        """对方已经有一页了，平台发的这条也打开它。"""
        if not self._free(db, key):
            return False
        if not db.execute(update(t).where(t.c.key == key).values(card=card)).rowcount:  # 退回过旧备份，表里没有了
            db.execute(insert(t).values(key=key, plan=plan, placed=-1, card=card, at=self.book.now()))
        return True
