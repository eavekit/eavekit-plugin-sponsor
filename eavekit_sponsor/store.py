from sqlalchemy import BigInteger, Column, Integer, LargeBinary, MetaData, String, Table, Text

meta = MetaData()
# 一笔赞助。没写留言的，设置成要看或者用昵称时才记
orders = Table(
    "sponsor_orders", meta,
    Column("id", Integer, primary_key=True),
    Column("tag", String(200), nullable=False, unique=True),  # 订单号算出来的指纹，只用来认重复，还原不出订单号
    Column("day", String(10), nullable=False),
    Column("amount", String(10), nullable=False),  # 空的是加的时候说好不公开
    Column("note", Text),  # 留言，用能力 vault 封好，处理完就清空
    Column("nick", Text),  # 爱发电的昵称，封好，处理完就清空
    Column("who", String(200)),  # 对方编号算出来的指纹，用来认出同一个人又赞助了
    Column("name", String(20)),  # 写进名单的名字
    Column("lantern", Integer),  # 1 是够得上“灯笼”那一档，写进名单时带上记号
    Column("held", Integer),  # 1 是可能处理过，不自动加
    Column("state", String(8), nullable=False, index=True),  # wait 等着看，added 加过，skipped 不加
    Column("at", BigInteger, nullable=False),  # 什么时候收进来或处理的，毫秒
)
# 一张感谢卡，或者一笔赞助的谢礼页
cards = Table(
    "sponsor_cards", meta,
    Column("id", Integer, primary_key=True),
    Column("tag", String(200), nullable=False, unique=True),  # 订单号的指纹，保证一笔只有一张
    Column("key", String(40), nullable=False, unique=True),  # 卡片地址里那串猜不到的字
    Column("day", String(10), nullable=False),
    Column("amount", String(10), nullable=False),
    Column("name", Text),  # 卡上的名字，封好，撤掉就清空
    Column("who", Text),  # 发给谁，封好，发出去就清空
    Column("state", String(8), nullable=False, index=True),  # wait 等人看名字，ready 排着，unsure 不知道对方收到没有，failed 没发成，hand 要自己发，sent 发了，gone 撤掉了
    Column("why", String(60), nullable=False, server_default=""),
    Column("other", Text),  # why 的其他语言
    Column("auto", Integer),  # 1 是链接已经由爱发电的自动回复发给对方了，不用再发
    Column("person", String(200), index=True),  # 对方编号算出来的指纹，用来认出同一个人的几笔
    Column("months", Integer),  # 一次付了几个月
    Column("said", Text),  # 没发成时爱发电的说明，盖掉了账号和令牌
    Column("at", BigInteger, nullable=False),
)
# 放进爱发电方案、还没人拿到的空链接。有人拿到就挪进 sponsor_cards，或者指到他已有的那一页
links = Table(
    "sponsor_links", meta,
    Column("key", String(40), primary_key=True),
    Column("plan", String(40), nullable=False, index=True),  # 给哪个方案的
    Column("placed", Integer, nullable=False),  # 0 不知道放进去没有，1 方案里有，-1 方案里没有
    Column("card", Integer),  # 对方先用订单号开过页的，这条也打开那一页。写的是 sponsor_cards 的编号
    Column("at", BigInteger, nullable=False),
)
# 站长放在谢礼页上的图。标题、档位、月份都一样的是一组
gifts = Table(
    "sponsor_gifts", meta,
    Column("id", Integer, primary_key=True),
    Column("title", String(40), nullable=False),
    Column("least", Integer, nullable=False),  # 每月满多少元才有
    Column("month", String(7), nullable=False),  # 2027-01 是那个月有赞助的才有，空的是一直有
    Column("name", String(80), nullable=False),  # 存下来的文件名
    Column("ratio", Integer, nullable=False),  # 宽是高的百分之几，排版用
    Column("size", Integer, nullable=False),
    Column("body", LargeBinary(16_000_000), nullable=False),
    Column("at", BigInteger, nullable=False),
)
# 只有一行：查到哪了。换了主密钥，或者退回了旧备份，从这里看得出来
pulse = Table(
    "sponsor_pulse", meta,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("beat", BigInteger, nullable=False),  # 上次开始查，毫秒，查没查成都算
    Column("done", BigInteger, nullable=False),  # 上次查成
    Column("floor", BigInteger, nullable=False),  # 这一刻以前下的单可能处理过，都等人看
    Column("mark", String(200), nullable=False),  # 主密钥的记号，换了就对不上
    Column("blank", String(20)),  # 上次查的时候，留空怎么算
    Column("since", BigInteger),  # 那种算法从什么时候起，毫秒
    Column("halt", String(200)),  # 上次往爱发电方案里追加没成的原因，写着就不再自动补
    Column("halted", Text),  # halt 的其他语言
    Column("before", Text),  # 那次追加前方案里的内容，封好
)
