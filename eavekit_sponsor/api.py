from base64 import b64encode
from typing import Annotated, Any
from urllib.parse import parse_qs, quote

from eavekit import Refuse, i18n, public
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from . import checks, pages
from .service import Book
from .text import T

QUIET = {"X-Robots-Tag": "noindex", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}


class Named(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=100)


class Added(Named):
    amount: bool = True


class Drawn(Named):
    by: str = Field("", max_length=100)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: str = Field(pattern=r"^[0-9a-f]{32}$")


class Gift(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=40)
    least: int = Field(ge=0, le=100000)
    month: str = Field("", max_length=7)
    name: str = Field(max_length=200)
    ratio: int = Field(100, ge=1, le=10000)  # 宽是高的百分之几
    data: str = Field(max_length=4_100_000)


async def filled(request: Request) -> str:
    """表单里的订单号。只有这一格，不为它多装一个解析表单的包。"""
    body = (await request.body())[:500].decode("ascii", "replace")
    return parse_qs(body).get("number", [""])[0]


def build(host, book: Book) -> APIRouter:
    api = APIRouter()
    Db = Annotated[Session, host.db()]
    Me = Annotated[Any, host.user("sponsor:manage")]
    cards = book.cards

    @api.get("/admin/sponsor")
    def look(me: Me, db: Db):
        """等着看的赞助，和最近加进名单的"""
        return i18n.local(book.look(db))

    @api.post("/admin/sponsor/fetch")
    def fetch(me: Me, db: Db):
        """现在就去爱发电查一次，没成就说原因"""
        return {"fresh": book.run(db)}

    @api.post("/admin/sponsor/{oid}/add")
    def add(oid: int, body: Added, me: Me, db: Db):
        """加进名单，名字可以先改，金额可以不写"""
        book.add(db, oid, body.name, body.amount)
        host.audit(db, me, "sponsor.add", str(oid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/{oid}/skip")
    def skip(oid: int, me: Me, db: Db):
        """不加，留言也删掉"""
        book.skip(db, oid)
        host.audit(db, me, "sponsor.skip", str(oid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/{oid}/down")
    def down(oid: int, me: Me, db: Db):
        """从名单里撤下来"""
        book.take_down(db, oid)
        host.audit(db, me, "sponsor.down", str(oid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/{oid}/again")
    def again(oid: int, me: Me, db: Db):
        """加过又没了的，照原样再加一次"""
        book.again(db, oid)
        host.audit(db, me, "sponsor.again", str(oid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/check")
    def check(me: Me, db: Db):
        """逐项测试连接，不改数据，也不发私信"""
        return i18n.local(checks.run(book, db))

    @api.post("/admin/sponsor/card/preview")
    def preview(body: Drawn, me: Me):
        """预览感谢卡，不存也不发。图片用 base64 写在 png 里"""
        return {"png": b64encode(cards.preview(body.name, body.by)).decode()}

    @api.post("/admin/sponsor/links/check")
    def links(me: Me, db: Db):
        """读一遍爱发电的方案，看随机回复里还有几条谢礼页链接。不改方案"""
        return cards.links.check(db)

    @api.post("/admin/sponsor/links")
    def make(body: Plan, me: Me, db: Db):
        """给一个方案新做一批空链接，由站长自己粘贴进去"""
        got = cards.links.make(db, body.plan)
        host.audit(db, me, "sponsor.links.make", body.plan)
        db.commit()
        return {"links": got}

    @api.post("/admin/sponsor/links/fill")
    def fill(body: Plan, request: Request, me: Me, db: Db):
        """往一个方案的随机回复末尾追加一批链接，不覆盖原有内容"""
        host.step_up(db, request, me, T("step.fill"))
        host.audit(db, me, "sponsor.links.fill", body.plan)
        db.commit()
        return cards.links.fill(db, body.plan)

    @api.post("/admin/sponsor/gifts")
    def add_gift(body: Gift, me: Me, db: Db):
        """往谢礼页放一张图，用 base64 写在 data 里。标题、档位、月份都一样的是一组"""
        book.gifts.add(db, body.title, body.least, body.month, body.name, body.ratio, body.data)
        host.audit(db, me, "sponsor.gift.add", body.title)
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/gifts/{gid}/delete")
    def drop_gift(gid: int, me: Me, db: Db):
        """删掉一组图"""
        host.audit(db, me, "sponsor.gift.delete", book.gifts.drop(db, gid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/card/try")
    def trial(me: Me, db: Db):
        """给自己的爱发电账号发一张样卡"""
        host.audit(db, me, "sponsor.card.try")
        cards.trial(db)
        return {"ok": True}

    @api.post("/admin/sponsor/card/{cid}/send")
    def send(cid: int, body: Named, me: Me, db: Db):
        """把卡发出去，名字可以先改。没发成过的也用它再发"""
        host.audit(db, me, "sponsor.card.send", str(cid))
        cards.send(db, cid, body.name)
        return {"ok": True}

    @api.post("/admin/sponsor/card/{cid}/done")
    def done(cid: int, me: Me, db: Db):
        """自己发过了，不用再发"""
        cards.done(db, cid)
        host.audit(db, me, "sponsor.card.done", str(cid))
        db.commit()
        return {"ok": True}

    @api.post("/admin/sponsor/card/{cid}/drop")
    def drop(cid: int, me: Me, db: Db):
        """撤掉这张卡，地址就打不开了"""
        cards.drop(db, cid)
        host.audit(db, me, "sponsor.card.drop", str(cid))
        db.commit()
        return {"ok": True}

    def page(text: str, status: int = 200) -> HTMLResponse:
        return HTMLResponse(text, status, {**QUIET, "Cache-Control": "no-store", "Content-Security-Policy": pages.POLICY})

    # find 和 .png 要写在 {key} 前面，不然先被它接走
    @api.get("/sponsor/card/find", dependencies=[public("给赞助的人用订单号打开自己的谢礼页，只有一个表单")])
    def find():
        """用订单号打开谢礼页的表单"""
        if not cards.links.on:
            return page(pages.lost(T("page.none")), 404)
        return page(pages.find())

    @api.post("/sponsor/card/find", dependencies=[public("凭订单号打开谢礼页，限制尝试次数")])
    def found(request: Request, db: Db, number: Annotated[str, Depends(filled)]):
        """核对订单号，转到他的谢礼页"""
        try:
            return RedirectResponse(book.gifts.find(db, host.client_ip(request), number), 303, {"Cache-Control": "no-store"})
        except Refuse as e:
            db.rollback()
            return page(pages.find(e.why), e.status_code)

    @api.get("/sponsor/card/{key}.png", dependencies=[public("给赞助的人看自己的感谢卡，地址猜不到")])
    def picture(key: str, db: Db):
        """一张感谢卡"""
        return Response(cards.picture(db, key), media_type="image/png", headers={
            **QUIET, "Cache-Control": "private, max-age=3600", "Content-Disposition": 'inline; filename="thanks.png"'})

    @api.get("/sponsor/card/{key}", dependencies=[public("给赞助的人看自己的谢礼页，地址猜不到")])
    def gift(key: str, db: Db):
        """一个人的谢礼页。刚付款、还没对上订单的，显示正在准备"""
        try:
            got = book.gifts.page(db, key)
        except Refuse as e:
            return page(pages.lost(e.why), e.status_code)
        return page(pages.gift(key, got) if got else pages.waiting(book.gifts.tired(key)))

    @api.get("/sponsor/card/{key}/{what}", dependencies=[public("谢礼页上的图和下载，地址猜不到，只给这个人有的")])
    def file(key: str, what: str, db: Db):
        """谢礼页上的一张图，或者一组图的压缩包"""
        body, kind, name = book.gifts.file(db, key, what)
        name = quote(i18n.local(name))
        how = "attachment" if kind == "application/zip" else "inline"
        if not isinstance(body, bytes):
            return StreamingResponse(body, media_type=kind, headers={**QUIET, "Cache-Control": "no-store", "Content-Disposition": f"{how}; filename*=UTF-8''{name}"})
        return Response(body, media_type=kind, headers={**QUIET, "Cache-Control": "private, max-age=600", "Content-Disposition": f"{how}; filename*=UTF-8''{name}"})

    return api
