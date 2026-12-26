"""赞助名单：定时查爱发电的新赞助，把名字加进网站的名单，给够数的人私信一张感谢卡。声明和接线放这里。"""

from eavekit import Permission, Plugin, Refuse, Setting, Task

from .api import build
from .names import NO
from .service import Book
from .store import meta
from .told import ASK, HIDE, NICK

WATCH = "加微信, 加QQ, 代写, 代开, 发票, 贷款, 博彩, 赌, 彩票, 色情, 约炮, 翻墙, 官方, 站长, 管理员"


class Sponsor(Plugin):
    name = "sponsor"
    title = "赞助名单"
    tags = ("网站", "内容", "通知")
    protocol = "0.1"
    version = "0.2.4"
    project = "eavekit/eavekit-plugin-sponsor"
    depends = ("eavekit/eavekit-plugin-safety >=0.1,<0.2", "eavekit/eavekit-plugin-publish >=0.2,<0.3")
    needs = ("vault", "content")
    metadata = meta
    sealed = (("sponsor_orders", "note", "sponsor.note"), ("sponsor_orders", "nick", "sponsor.nick"),
              ("sponsor_cards", "name", "sponsor.card"), ("sponsor_cards", "who", "sponsor.who"))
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
        Setting("sponsor_card", "感谢卡起始日期", "", "选填，留空则不启用。对此日期及之后达到金额的赞助自动生成感谢卡，并通过你的爱发电账号私信发送链接。需先填写“感谢卡地址前缀”",
                careful=True),
        Setting("sponsor_card_from", "感谢卡最低金额", 66, "一次支付多个月的，按月均金额计算", unit="元", least=1, most=100000),
        Setting("sponsor_card_at", "感谢卡地址前缀", "", "要送感谢卡才填。最省事是写后台的地址；想用专属的，写成 https://thanks.example.com/card 这样，先照说明在网关加几行",
                careful=True),
        Setting("sponsor_card_by", "感谢卡落款", "", "显示在感谢卡日期之后，最多 12 个汉字；留空则只显示日期。更改后，已发送的感谢卡同步更新"),
        Setting("sponsor_card_words", "感谢卡私信内容", "谢谢你，和我一起修好了这段屋檐。这张卡送给你，点开存下来就行：", "链接会接在后面"),
        Setting("sponsor_file", "名单文件", "data/sponsor.yml", "网站仓库里的位置，名单写在里面的 people 下面"),
        Setting("sponsor_api", "爱发电的接口地址", "https://afdian.com", "仅在爱发电更换域名时修改", careful=True),
    )
    tasks = (Task("查爱发电的新赞助", "fetch", 10),)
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

    def troubles(self, db):
        return self.book.troubles(db)

    def badge(self, db, user):
        if not self.kit.host.can(user, "sponsor:manage"):
            return 0
        return self.book.many(db) + self.book.cards.stuck(db)

    def routers(self):
        return [build(self.kit.host, self.book)]
