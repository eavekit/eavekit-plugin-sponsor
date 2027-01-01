"""赞助名单：定时查爱发电的新赞助，把名字加进网站的名单，付款的人自动收到自己的谢礼页。声明和接线放这里。"""

import logging

from eavekit import Permission, Plugin, Refuse, Setting, Task

from .api import build
from .cards import CARD
from .gifts import LAMP, WALL
from .names import NO
from .service import Book
from .store import meta
from .told import ASK, HIDE, NICK

log = logging.getLogger("eavekit.sponsor")
WATCH = "加微信, 加QQ, 代写, 代开, 发票, 贷款, 博彩, 赌, 彩票, 色情, 约炮, 翻墙, 官方, 站长, 管理员"


class Sponsor(Plugin):
    name = "sponsor"
    title = "赞助名单"
    tags = ("网站", "内容", "通知")
    protocol = "0.1"
    version = "0.3.1"
    project = "eavekit/eavekit-plugin-sponsor"
    depends = ("eavekit/eavekit-plugin-safety >=0.1,<0.2", "eavekit/eavekit-plugin-publish >=0.2,<0.3")
    needs = ("vault", "content", "step_up")
    metadata = meta
    sealed = (("sponsor_orders", "note", "sponsor.note"), ("sponsor_orders", "nick", "sponsor.nick"),
              ("sponsor_cards", "name", "sponsor.card"), ("sponsor_cards", "who", "sponsor.who"), ("sponsor_pulse", "before", "sponsor.before"))
    large_bodies = (("POST", "/admin/sponsor/gifts"),)
    permissions = (Permission("sponsor:manage", "管理新赞助、赞助名单和感谢卡", "赞助"),)
    settings = (
        Setting("sponsor_user", "爱发电的 user_id", "", "在爱发电的开发者页面", careful=True),
        Setting("sponsor_token", "爱发电的 Token", "", "在爱发电的开发者页面生成，加密保存", secret=True, careful=True),
        Setting("sponsor_since", "赞助起始日期", "", "必填，格式为 2026-01-31。只获取此日期及之后的赞助；留空则不查询爱发电"),
        Setting("sponsor_blank", "未填写名称时的处理方式", HIDE, "适用于未注明显示名称的赞助。更改仅对之后的赞助生效，请同步更新爱发电上的说明",
                choices=(HIDE, ASK, NICK), careful=(ASK, NICK)),
        Setting("sponsor_hide", "不公开关键词", ", ".join(NO),
                "留言与关键词完全一致时自动忽略，多个用逗号分隔", many=True),
        Setting("sponsor_auto", "自动加入名单", False, "关闭时所有赞助都需手动确认；启用后，无异常的赞助自动加入名单", careful=(True,)),
        Setting("sponsor_words", "需人工确认的关键词", WATCH, "名称包含这些关键词时不自动加入，多个用逗号分隔", many=True),
        Setting("sponsor_card", "感谢卡起始日期", "",
                "选填，留空则不发私信。此日期及之后达到“谢礼档位”中感谢卡金额的赞助自动生成感谢卡，通过你的爱发电账号私信发送链接。填写“谢礼页方案”后不再发送",
                careful=True),
        Setting("sponsor_card_at", "感谢卡地址前缀", "", "发送感谢卡时必填，可使用后台地址。使用专属域名时，格式为 https://thanks.example.com/card，并按说明文档配置网关",
                careful=True),
        Setting("sponsor_card_plan", "谢礼页方案", "", "选填。填写方案 ID，即方案赞助链接中 plan_id= 后的 32 位字符，多个用逗号分隔，也可在赞助名单页逐条添加和移除。"
                "付款后由爱发电自动回复谢礼页链接，不再发送私信。填写后请到赞助名单页补充链接",
                many=True, careful=True),
        Setting("sponsor_card_fill", "自动补充谢礼页链接", False, "启用后，某个方案的链接少于 5 条时，自动在爱发电的随机回复末尾追加 20 条，不更改原有内容", careful=(True,)),
        Setting("sponsor_card_tiers", "谢礼档位", f"5 {CARD}, 15 {WALL}, 88 {LAMP}",
                f"每项写每月金额和内容，多个用逗号分隔。“{CARD}”“{WALL}”“{LAMP}”自动送出，其他内容视为实物，谢礼页会提示对方在爱发电填写地址",
                many=True),
        Setting("sponsor_card_page", "谢礼页留言", "谢谢你的支持。", "显示在谢礼页上，留空则不显示"),
        Setting("sponsor_card_by", "感谢卡落款", "", "显示在日期之后，最多 12 个汉字；留空则只显示日期。更改后，已发送的感谢卡同步更新"),
        Setting("sponsor_card_words", "感谢卡私信内容", "谢谢你，和我一起修好了这段屋檐。这张卡送给你，点开存下来就行：", "链接会接在后面"),
        Setting("sponsor_file", "名单文件", "data/sponsor.yml", "名单在网站仓库中的位置，写入文件的 people 项"),
        Setting("sponsor_api", "爱发电的接口地址", "https://afdian.com", "仅在爱发电更换域名时修改", careful=True),
    )
    tasks = (Task("查询爱发电的新赞助", "fetch", 10),)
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
