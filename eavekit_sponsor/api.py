from base64 import b64encode
from typing import Annotated, Any

from eavekit import public
from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from . import checks
from .service import Book


class Named(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=100)


class Added(Named):
    amount: bool = True


class Drawn(Named):
    by: str = Field("", max_length=100)


def build(host, book: Book) -> APIRouter:
    api = APIRouter()
    Db = Annotated[Session, host.db()]
    Me = Annotated[Any, host.user("sponsor:manage")]
    cards = book.cards

    @api.get("/admin/sponsor")
    def look(me: Me, db: Db):
        """等着看的赞助，和最近加进名单的"""
        return book.look(db)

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
        return checks.run(book, db)

    @api.post("/admin/sponsor/card/preview")
    def preview(body: Drawn, me: Me):
        """预览感谢卡，不存也不发。图片用 base64 写在 png 里"""
        return {"png": b64encode(cards.preview(body.name, body.by)).decode()}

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

    @api.get("/sponsor/card/{key}.png", dependencies=[public("给赞助的人看自己的感谢卡，地址猜不到")])
    def picture(key: str, db: Db):
        """一张感谢卡"""
        return Response(cards.picture(db, key), media_type="image/png", headers={
            "Cache-Control": "private, max-age=3600", "X-Robots-Tag": "noindex", "X-Content-Type-Options": "nosniff", "Content-Disposition": 'inline; filename="thanks.png"'})

    return api
