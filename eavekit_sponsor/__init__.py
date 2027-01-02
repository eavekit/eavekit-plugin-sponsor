"""赞助名单：定时查爱发电的新赞助，把名字加进网站的名单，付款的人自动收到自己的谢礼页。声明和接线放这里。"""

import logging

from eavekit import Permission, Plugin, Refuse, Setting, Task

from .api import build
from .cards import CARD
from .gifts import LAMP, WALL
from .names import NO
from .service import Book
from .store import meta
from .text import T
from .told import ASK, HIDE, NICK, SAID

log = logging.getLogger("eavekit.sponsor")
WATCH = "加微信, 加QQ, 代写, 代开, 发票, 贷款, 博彩, 赌, 彩票, 色情, 约炮, 翻墙, 官方, 站长, 管理员"  # i18n: 存成设置的默认值


class Sponsor(Plugin):
    name = "sponsor"
    title = "赞助名单"
    tags = ("网站", "内容", "通知")
    protocol = "0.1"
    version = "0.3.3"
    project = "eavekit/eavekit-plugin-sponsor"
    depends = ("eavekit/eavekit-plugin-safety >=0.1,<0.2", "eavekit/eavekit-plugin-publish >=0.2,<0.3")
    needs = ("vault", "content", "step_up")
    metadata = meta
    sealed = (("sponsor_orders", "note", "sponsor.note"), ("sponsor_orders", "nick", "sponsor.nick"),
              ("sponsor_cards", "name", "sponsor.card"), ("sponsor_cards", "who", "sponsor.who"), ("sponsor_pulse", "before", "sponsor.before"))
    large_bodies = (("POST", "/admin/sponsor/gifts"),)
    permissions = (Permission("sponsor:manage", T("perm.manage"), T("perm.group")),)
    settings = (
        Setting("sponsor_user", T("set.user"), "", T("set.user.help"), careful=True),
        Setting("sponsor_token", T("set.token"), "", T("set.token.help"), secret=True, careful=True),
        Setting("sponsor_since", T("set.since"), "", T("set.since.help")),
        Setting("sponsor_blank", T("set.blank"), HIDE, T("set.blank.help"),
                choices=(HIDE, ASK, NICK), labels=SAID, careful=(ASK, NICK)),
        Setting("sponsor_hide", T("set.hide"), ", ".join(NO),
                T("set.hide.help"), many=True),
        Setting("sponsor_auto", T("set.auto"), False, T("set.auto.help"), careful=(True,)),
        Setting("sponsor_words", T("set.words"), WATCH, T("set.words.help"), many=True),
        Setting("sponsor_card", T("set.card"), "",
                T("set.card.help"),
                careful=True),
        Setting("sponsor_card_at", T("set.card_at"), "", T("set.card_at.help"),
                careful=True),
        Setting("sponsor_card_plan", T("set.card_plan"), "", T("set.card_plan.help"),
                many=True, careful=True),
        Setting("sponsor_card_fill", T("set.card_fill"), False, T("set.card_fill.help"), careful=(True,)),
        Setting("sponsor_card_tiers", T("set.card_tiers"), f"5 {CARD}, 15 {WALL}, 88 {LAMP}",
                T("set.card_tiers.help", card=CARD, wall=WALL, lamp=LAMP),
                many=True),
        Setting("sponsor_card_page", T("set.card_page"), "谢谢你的支持。", T("set.card_page.help")),  # i18n: 设置的默认值
        Setting("sponsor_card_by", T("set.card_by"), "", T("set.card_by.help")),
        Setting("sponsor_card_words", T("set.card_words"), "谢谢你，和我一起修好了这段屋檐。这张卡送给你，点开存下来就行：", T("set.card_words.help")),  # i18n: 设置的默认值
        Setting("sponsor_file", T("set.file"), "data/sponsor.yml", T("set.file.help")),
        Setting("sponsor_api", T("set.api"), "https://afdian.com", T("set.api.help"), careful=True),
    )
    tasks = (Task("查询爱发电的新赞助", "fetch", 10, title=T("task.fetch")),)
    slots = {"monitor.checks": "troubles", "menu.badge": "badge"}

    def setup(self, kit):
        self.kit, self.book = kit, Book(kit)

    def fetch(self, db):
        if self.book.missing():
            return
        try:
            self.book.run(db)
        except Refuse:  # 原因已经记下，页面和告警里看得到
            db.rollback()
            return
        try:
            self.book.cards.links.tend(db)
        except Refuse as e:  # 没读到方案，或者肯定没写进去，下次再来
            db.rollback()
            log.warning("没能自动补充谢礼页链接：%s", e.why)

    def troubles(self, db):
        return self.book.troubles(db)

    def badge(self, db, user):
        if not self.kit.host.can(user, "sponsor:manage"):
            return 0
        return self.book.many(db) + self.book.cards.stuck(db)

    def routers(self):
        return [build(self.kit.host, self.book)]
