from sqlalchemy import BigInteger, Column, Integer, MetaData, String, Table, Text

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
    Column("held", Integer),  # 1 是可能处理过，不自动加
    Column("state", String(8), nullable=False, index=True),  # wait 等着看，added 加过，skipped 不加
    Column("at", BigInteger, nullable=False),  # 什么时候收进来或处理的，毫秒
)
# 一张感谢卡
cards = Table(
    "sponsor_cards", meta,
    Column("id", Integer, primary_key=True),
    Column("tag", String(200), nullable=False, unique=True),  # 订单号的指纹，保证一笔只有一张
    Column("key", String(40), nullable=False, unique=True),  # 卡片地址里那串猜不到的字
    Column("day", String(10), nullable=False),
    Column("amount", String(10), nullable=False),
    Column("name", Text),  # 卡上的名字，封好，撤掉就清空
    Column("who", Text),  # 发给谁，封好，发出去就清空
    Column("state", String(8), nullable=False, index=True),  # wait 等人看名字，ready 排着，unsure 不知道对方收到没有，failed 没发成，sent 发了，gone 撤掉了
    Column("why", String(60), nullable=False, server_default=""),
    Column("said", Text),  # 没发成时爱发电的说明，盖掉了账号和令牌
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
)
