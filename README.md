<img src="docs/banner.svg" width="100%" alt="赞助名单：谁点了一盏灯，记得写上名字">

# 赞助名单

同步爱发电赞助，确认后加入网站赞助名单。

## 做什么

- 每 10 分钟查一次爱发电，留言里写着“名单：小明”的，名字、金额、日期都填好了等你点。
- 没写名字的怎么算，在“未填写名称时的处理方式”里选：“不公开”（默认，不收也不看昵称；开了感谢卡又够数的，画卡时才查昵称，卡只给本人）、“等我点”（填好爱发电昵称等你）、“用爱发电昵称”（直接用）。写了“不公开”的一律略过，哪些话算不公开也能改。
- 除了名字还有别的话的，都先给你看，不猜对方愿不愿意公开。
- 页面上有一段照现在的设置写好的说明，复制到爱发电就行，两边说法不会对不上。
- 名字里有网址、看不见的字符，点了也加不上。像联系方式、有需人工确认的关键词、和名单里重名、留言里还有别的话的，会标出来。
- 加进去走发布插件的队列，和你在后台改资料是同一条路。加错了能撤下，也可以不写金额。
- 想省事就打开“自动加入名单”，没有疑问的直接上，拿不准的还是等你。
- “测试连接”逐项查 user_id、Token、接口地址、赞助起始日期、名单文件和感谢卡地址，没通过的写明怎么改。只看不改，也不发私信。
- “预览感谢卡”改名称和落款马上看到样子，和寄出去的是同一段代码画的。没填设置也能用，不存也不发。
- 填了“谢礼页方案”，付款后爱发电当场回一条链接，打开就是这个人自己的页面：写着名字的感谢卡和壁纸、你按档位放的图、你的一段话。续费还是同一页，多出当月的新图，满一年多一张周年卡。你不用动手。
- 没收到链接的（自选金额、以前的老赞助者、链接丢了的），用爱发电的订单号就能打开自己的页面。
- 不用谢礼页的，填“感谢卡起始日期”，达到“谢礼档位”里感谢卡金额的（默认每月 5 元）自动画一张卡，把链接私信给对方。一笔只送一张，没发成的停下来等你，不自己重发。写了“不公开”的也送，卡只给本人看。

不做的：接收爱发电的推送。只由自己去问，就不用多开一个谁都能敲的地址，也没人能冒充。

## 安装和开关

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Safety(), Publish(), Sponsor()])
```

1. 先装好发布插件，网站仓库能正常发布。
2. 在爱发电的开发者页面拿到 user_id，生成 Token，填进设置。Token 别写进命令和聊天。
3. 填“赞助起始日期”，不确定就填今天。这天也算在内，更早的不收，按爱发电订单号开头的日期算。后面两个日期再早，也越不过它。
4. 在后台点“测试连接”，都通过了再点“立即查询”。
5. 选好“未填写名称时的处理方式”，把赞助名单页上的说明复制到爱发电。改这一项只管改之后来的：以前的人没看过新说明，照旧按不公开算。
6. 要用谢礼页，照下面“谢礼页”一节。只想私信感谢卡：先点“预览感谢卡”看样子，再填“感谢卡地址前缀”和“感谢卡落款”，点“测试连接”和“发送测试感谢卡”，收到了再填“感谢卡起始日期”。

“名单：小明”里的“名单”换成“名字”“昵称”“署名”也认，要写在一行的开头。

页面用现成的：`import sponsor from 'eavekit-sponsor-web/page.js'`，把 `sponsor(host)` 放进 `createKit` 的 `plugins`。装了插件管理的站点，在后台装上就有。

要协议 0.1，SQLite 或 PostgreSQL 都行，不用参数。站点每分钟调一次 `kit.run_tasks(db)`。

每次启动后的第一次查，插件都当成可能退回过旧备份、换过主密钥：那之前下的单、正排着的，都停下等你核对，不自动加，也不自动发卡。停了半小时以上也一样。所以重启前后几分钟新来的，要你点一下。

不要谢礼页：清空“谢礼页方案”，再到爱发电删掉随机回复里的链接，已经有主的页面还能打开。不要感谢卡：清空“感谢卡起始日期”，已经送出去的还能打开。不要它：清空 Token 就不再查，或者从清单里去掉，重启。

### 谢礼页怎么开

1. 填“感谢卡地址前缀”和“感谢卡落款”。用专属域名的，照“设置”一节配好网关。
2. 在“谢礼页方案”里粘贴各个方案的赞助链接，用逗号分隔。
3. 点“测试连接”，“谢礼页方案”和“感谢卡地址”都要通过。这一步只读，不改你的方案。
4. 每个方案点一次“补充 20 条”。它只往方案的随机回复末尾追加，不覆盖，也不动固定的自动回复；写之前先读，读不到就不写，写完再读一遍核对。不放心就用“复制 20 条”自己粘贴。
5. 在“谢礼档位”里写每月满多少元给什么，例如 `5 感谢卡, 15 名字壁纸, 39 每年一次明信片和贴纸, 88 灯笼`。“感谢卡”“名字壁纸”“灯笼”自动送出，灯笼写进网站的名单；别的当成你要寄的东西，谢礼页上写着，并提示对方在爱发电填收货地址。插件不收也不存地址，寄没寄你自己记。改了档位，以前的赞助者也照新的看；灯笼只管改之后来的。
6. 上传各档的图，按“每月金额”分档。标题、金额、月份都一样的是一组，写了月份的只给那个月有赞助的人。
7. 拿最便宜的方案真付一笔，从头走一遍，再打开“自动补充谢礼页链接”。
8. 点“复制订单号入口”，把地址放到赞助页和爱发电的简介里。

名字只用留言里写的，没写就是“路过的人”。有疑问的，页面先写“路过的人”，等你在后台点过再换。页面上不写金额。图发出去以后，挡不住对方转发。

自动补充对不上时会停下来提醒，并留着追加前的内容。点“检查自动回复”，看过没问题就接着补。

爱发电的文档没写、要真付款才知道的：自动续费时回不回新链接（不回也不要紧，老链接会添新图），会不会把同一条发给两个人。撞上时页面归先来的，后一位标成“需要手动发送”，他也能用订单号打开自己的。

退回旧备份以后，撤掉的卡会重新打开，在后台改过的名字回到留言里的，自动补充会多加一批。换主密钥以后，旧链接还能打开，但名字变成“路过的人”，续费也不再并进原来那一页。上传的图存在数据库里，每次备份都会带上。

用订单号打开，每个地址 10 分钟最多试 8 次，所有人一共 100 次。写错的、没付款的、不存在的，说法都一样。

## 依赖

- 要一起装：[安全防护](https://github.com/eavekit/eavekit-plugin-safety) 0.1.x、[发布](https://github.com/eavekit/eavekit-plugin-publish) 0.2.x。站点自己给 `vault` 的，在 `site.toml` 里写明替代：

```toml
[replace]
"eavekit/eavekit-plugin-safety" = "site"
```

- 必须有的：能力 `vault`，封留言、昵称和对方的编号，给订单号和编号算指纹，用途是 `sponsor.note`、`sponsor.nick`、`sponsor.card`、`sponsor.who`、`sponsor.order`、`sponsor.key`、`sponsor.sample`、`sponsor.link` 和 `sponsor.before`；能力 `content`，读写名单文件；站点的 `step_up`，改你的爱发电方案前重新验证身份。
- 往公共位置 `monitor.checks` 放了连着约一小时查不到爱发电、有感谢卡没发出去，谢礼页链接快用完、没补上，往 `menu.badge` 放了有几笔等着看。
- 会连爱发电的[接口](https://afdian.com/p/9c65d9cc617011ed81c352540025c377)：查订单、查赞助者、查随机回复、读方案，连不上就等下一次。会改东西的只有两样：往方案的随机回复末尾追加链接，要你点或者打开自动补充；发私信，填了“感谢卡起始日期”又没用谢礼页才发，只能发文字，所以私信里是链接。发不出去时后台会提醒，点“复制私信”自己发。
- 卡上的字是 [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font) 像素字体，SIL OFL 1.1，许可证随包带着。画图只用标准库，不用另装东西。

名单文件长这样，写在 `people` 下面，别的内容和注释不动：

```yaml
people:
  - { name: '小明', date: 2026-01-31, amount: '5.00', way: 爱发电 }
```

填了“谢礼页方案”以后，按月均达到“谢礼档位”里“灯笼”那一档的，多写一个 `lantern: true`，网站可以给他画盏灯笼。选了不显示金额的不写。每笔赞助一条，续费是新加一条，网站自己按名字合并。

## 设置

| 键 | 名字 | 默认 | 说明 |
|---|---|---|---|
| `sponsor_user` | 爱发电的 user_id | 空 | 在爱发电的开发者页面 |
| `sponsor_token` | 爱发电的 Token | 空 | 在爱发电的开发者页面生成，加密保存 |
| `sponsor_since` | 赞助起始日期 | 空 | 必填，格式为 2026-01-31。只获取此日期及之后的赞助，按北京时间计算；留空则不查询 |
| `sponsor_auto` | 自动加入名单 | 关 | 关闭时所有赞助都需手动确认；启用后，无异常的自动加入，待处理的也会一并加入 |
| `sponsor_blank` | 未填写名称时的处理方式 | 不公开 | “不公开”“等我点”“用爱发电昵称”选一个，仅对之后的赞助生效 |
| `sponsor_hide` | 不公开关键词 | 见代码 | 留言与关键词完全一致时自动忽略，多个用逗号分隔 |
| `sponsor_words` | 需人工确认的关键词 | 见代码 | 名称包含这些关键词时不自动加入，多个用逗号分隔 |
| `sponsor_card` | 感谢卡起始日期 | 空 | 留空则不发私信。此日期及之后达到金额的，自动生成感谢卡并私信发送。填写“谢礼页方案”后不再发送 |
| `sponsor_card_at` | 感谢卡地址前缀 | 空 | 要送感谢卡才填。写后台的地址，或者专属的，例如 `https://thanks.example.com/card`，见下面 |
| `sponsor_card_plan` | 谢礼页方案 | 空 | 粘贴方案的赞助链接，多个用逗号分隔。付款后由爱发电自动回复谢礼页链接 |
| `sponsor_card_fill` | 自动补充谢礼页链接 | 关 | 启用后，某个方案少于 5 条时自动追加 20 条，不更改原有内容，每次都有操作记录 |
| `sponsor_card_tiers` | 谢礼档位 | 5 感谢卡, 15 名字壁纸, 88 灯笼 | 每项写每月金额和内容，多个用逗号分隔，见“谢礼页怎么开” |
| `sponsor_card_page` | 谢礼页留言 | 谢谢你的支持。 | 显示在谢礼页上，留空则不显示 |
| `sponsor_card_by` | 感谢卡落款 | 空 | 显示在日期之后，最多 12 个汉字，超出部分截去；留空则只显示日期 |
| `sponsor_card_words` | 感谢卡私信内容 | 见代码 | 链接会接在后面 |
| `sponsor_file` | 名单文件 | `data/sponsor.yml` | 网站仓库里的位置，发布插件的 `publish_paths` 要包括它 |
| `sponsor_api` | 爱发电的接口地址 | `https://afdian.com` | 仅在爱发电更换域名时修改 |

卡片想用专属的网址，在那个域名的 nginx 里加这几行，把 `admin.example.com` 和端口换成自己的，再把“感谢卡地址前缀”改成 `https://thanks.example.com/card`。只放行谢礼页和卡片，后台别的地方一个也不露；以前发出去的链接照样能开。`X-Real-IP` 不能省，订单号的次数按它算。限速也不要省：画图和打包要用不少处理器，没有它，一条链接就能把后台拖慢。

```nginx
# 写在 server 外面
limit_req_zone $binary_remote_addr zone=thanks_page:1m rate=20r/s;
limit_req_zone $binary_remote_addr zone=thanks_draw:1m rate=3r/s;
limit_conn_zone $binary_remote_addr zone=thanks_one:1m;
limit_conn_zone $server_name zone=thanks_all:1m;
limit_req_status 429;
limit_conn_status 429;

# 写在 server 里面
location ~ "^/(?:sponsor/)?card/([A-Za-z0-9_-]{22}(?:/[0-9]+\.(?:png|jpg|gif|webp))?)$" {
    limit_except GET { deny all; }
    limit_req zone=thanks_page burst=100 nodelay;
    proxy_pass http://127.0.0.1:8190/sponsor/card/$1;
    proxy_set_header Host admin.example.com;
    proxy_set_header Cookie "";
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
}
location ~ "^/(?:sponsor/)?card/([A-Za-z0-9_-]{22}(?:\.png|/[a-z]+\.png))$" {
    limit_except GET { deny all; }
    limit_req zone=thanks_draw burst=12;
    limit_conn thanks_all 60;
    proxy_pass http://127.0.0.1:8190/sponsor/card/$1;
    proxy_set_header Host admin.example.com;
    proxy_set_header Cookie "";
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
}
location ~ "^/(?:sponsor/)?card/([A-Za-z0-9_-]{22}/[0-9]+\.zip)$" {
    limit_except GET { deny all; }
    limit_req zone=thanks_draw burst=6;
    limit_conn thanks_one 1;
    proxy_pass http://127.0.0.1:8190/sponsor/card/$1;
    proxy_set_header Host admin.example.com;
    proxy_set_header Cookie "";
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
}
location ~ "^/(?:sponsor/)?card/(find)$" {
    limit_except GET POST { deny all; }
    limit_req zone=thanks_draw burst=6;
    client_max_body_size 1k;
    proxy_pass http://127.0.0.1:8190/sponsor/card/$1;
    proxy_set_header Host admin.example.com;
    proxy_set_header Cookie "";
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
}
```

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `sponsor:manage` | 管理新赞助、赞助名单和感谢卡 | 站长 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /admin/sponsor` | `sponsor:manage` | 等着看的赞助，最近加的 20 位，感谢卡，还差什么没填，上次查得怎样 |
| `POST /admin/sponsor/fetch` | `sponsor:manage` | 现在就查一次，没成回 502 和原因 |
| `POST /admin/sponsor/{oid}/add` | `sponsor:manage` | 加进名单，名字放在请求体的 `name`，可以改；`amount` 是 `false` 就不写金额 |
| `POST /admin/sponsor/{oid}/skip` | `sponsor:manage` | 不加 |
| `POST /admin/sponsor/{oid}/down` | `sponsor:manage` | 从名单里撤下来 |
| `POST /admin/sponsor/{oid}/again` | `sponsor:manage` | 加过又没了的，照原样再加一次 |
| `POST /admin/sponsor/check` | `sponsor:manage` | 测试连接，逐项给出通过、没通过和原因，外加一张十几分钟后失效的测试卡片 |
| `POST /admin/sponsor/card/preview` | `sponsor:manage` | 照 `name` 和 `by` 画一张感谢卡，图片用 base64 放在 `png`。不存也不发 |
| `POST /admin/sponsor/links/check` | `sponsor:manage` | 读一遍各个方案，看随机回复里还有几条谢礼页链接。不改方案 |
| `POST /admin/sponsor/links` | `sponsor:manage` | 给 `plan` 新做 20 条空链接，自己粘贴用 |
| `POST /admin/sponsor/links/fill` | `sponsor:manage` | 往 `plan` 的随机回复末尾追加 20 条，要重新验证身份 |
| `POST /admin/sponsor/gifts` | `sponsor:manage` | 往谢礼页放一张图，用 base64 放在 `data`，最大 3 MB |
| `POST /admin/sponsor/gifts/{gid}/delete` | `sponsor:manage` | 删掉一组图 |
| `POST /admin/sponsor/card/try` | `sponsor:manage` | 给自己的爱发电账号发一张样卡 |
| `POST /admin/sponsor/card/{cid}/send` | `sponsor:manage` | 把卡发出去，名字放在 `name`。没成回 502 和原因 |
| `POST /admin/sponsor/card/{cid}/done` | `sponsor:manage` | 自己发过了，不用再发 |
| `POST /admin/sponsor/card/{cid}/drop` | `sponsor:manage` | 撤掉，链接就打不开了 |
| `GET /sponsor/card/find` | 谁都能调 | 用订单号打开谢礼页的表单 |
| `POST /sponsor/card/find` | 谁都能调 | 核对表单里的 `number`，对了转到那个人的谢礼页。限制次数 |
| `GET /sponsor/card/{key}` | 谁都能调 | 一个人的谢礼页，地址里有 22 个字，猜不到 |
| `GET /sponsor/card/{key}/{what}` | 谁都能调 | 谢礼页上的一张图或一组图的压缩包，只给这个人有的 |
| `GET /sponsor/card/{key}.png` | 谁都能调 | 一张感谢卡，地址里有 22 个随机的字，猜不到。不让搜索引擎收 |

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `sponsor_orders` | 收进来的赞助：日期、金额、留言、昵称、处理成什么样 | 有。留言和昵称加密，处理完就清空；加进名单的名字留着，撤下就清空 |
| `sponsor_cards` | 感谢卡和谢礼页：日期、金额、几个月、名字、发给谁、发成没有 | 有。名字和发给谁加密；发给谁发出去就清空，名字撤掉卡就清空 |
| `sponsor_links` | 放进方案、还没人拿到的空链接 | 没有 |
| `sponsor_gifts` | 你上传到谢礼页的图，一共最多 60 MB | 没有 |
| `sponsor_pulse` | 查到哪了，一行，用来看出退回过备份或换过主密钥；补充没成时，追加前方案里的内容，加密 | 没有 |

订单号和用户编号只存指纹，用来认重复、认出老朋友，续费的靠它打开同一页；要发卡的才把编号加密存着，发完就清空。没发成时留下爱发电的说明，里面的账号和 Token 先盖掉。收件人、电话、地址读到就丢。这些都不进日志。

## 停用和移除

停用后不再查，已经上名单的不受影响。送出去的卡和谢礼页会打不开。不再要了，先到爱发电删掉随机回复里的链接，再备份，删 `sponsor_orders`、`sponsor_cards`、`sponsor_links`、`sponsor_gifts`、`sponsor_pulse` 五张表；去爱发电的开发者页面重新生成 Token，旧的就作废。

## 升级记录

### 0.3.0

新增谢礼页：付款后爱发电当场回一条链接，打开就是这个人自己的页面，有写着名字的感谢卡、手机和电脑壁纸、按档位放的图、你的留言；续费是同一页，满一年有周年卡。自选金额和老赞助者用订单号打开。默认不开，怎么开见“谢礼页怎么开”。

链接快用完时能自动补充，默认关着。往你的爱发电方案里只追加，不覆盖。

新设置“谢礼页方案”“谢礼档位”“自动补充谢礼页链接”“谢礼页留言”。填了“谢礼页方案”就不再发私信，还排着没发的改成“需要手动发送”。没填的，照旧按“感谢卡起始日期”发私信。

**“感谢卡最低金额”没有了**，改由“谢礼档位”决定，两边共用。以前填的金额不再读，默认从每月 5 元起送。用私信送卡、想保持原来 66 元的，升级后把“谢礼档位”里的 `5 感谢卡` 改成 `66 感谢卡`。以前没够数、现在够了的，只列出来等你确认，不会自己发。

用专属域名的，要按新的几行改网关，不然谢礼页打不开；以前发出去的卡不受影响。站点要给能力 `step_up`。名单文件里会多出 `lantern: true`，网站先认得它再升级。多了两张表和几列，升级时自动加。能退回 0.2.4，退回后谢礼页打不开，先到爱发电删掉随机回复里的链接。

### 0.2.4

感谢卡的落款能自己写了，新设置“感谢卡落款”（`sponsor_card_by`）。以前固定写着“沐阳先生”，现在默认空着，卡上只有日期，赞助页会提醒。

新增“预览感谢卡”和“测试连接”：不用寄出去就能看到卡片，哪一项没填对也能一次查清。

感谢卡没发成时，写出爱发电的说明和接下来怎么做，“复制私信”放在最前面。测试发的单独列在“测试记录”，不算待处理。

后台的按钮、提示、报错和设置名换成软件里通行的说法，例如“现在查一次”改成“立即查询”，“撤下”改成“移除”。设置的键、存着的值和接口都没有变，不用重新填。“等我点”是存着的值，没有改。

**升级以后要做一件事**：正在送感谢卡的，到设置里填上落款。卡是打开时现画的，填好以前，已经送出去的那些也会没有落款；填上就都回来了。

多了一列，升级时自动加。最低要求没有变。能直接退回 0.2.3，退回后又是固定的落款。

### 0.2.3

- “留言留空怎么算”自己选，默认是“不公开”。它代替原来的“默认上名单从哪天起”：`sponsor_open` 不再用，填过的不会自动变成“用爱发电昵称”，要用就自己选。
- 哪些留言算不公开，也能自己改。写了的直接略过，不用再点。
- 页面上有照设置写好的说明，能复制到爱发电。
- 感谢卡能用专属的网址，路径也随你定。填过的后台地址照旧能用；带路径的（比如后台装在 `/base` 下面）要在后面补上 `/sponsor/card`。
- 两个日期换了名字，写明那天算不算、空着会怎样：“只看哪天起的赞助”“哪天起自动送感谢卡”。键和填过的值不变。

多了两列，自动加。能退回 0.2.2，退之前先确认 `sponsor_open` 是空的。

### 0.2.2

前端的写法换成 `blocks`，`sponsorPlugin({ menus })` 改成 `sponsorPlugin({ blocks })`，页面和地址不变。页面上的时间按站点设的时区写（`host.zone`），站点没说就按设备的。

框架 0.1.13 起都能用，0.1.23 起只认这种写法，所以先更新它，再换框架。没有升级步骤，框架还在 0.1.22 以前的，能直接退回 0.2.1。

### 0.2.1

带上两张截图，插件管理 0.5.0 起在市场里看得到。功能没变，没有升级步骤，能直接退回 0.2.0。

### 0.2.0

- 能默认上名单：没写名字的用爱发电昵称，写了“不公开”的不放。默认不开。
- 能自动送感谢卡。默认不开。
- “名单：”要写在一行开头才算。像联系方式、网址的，除了名字还有别的话的，都等人看；同一个人又赞助了，不算重名。
- 有一条留言解不开时，后面的照样自动加；自动加的也有操作记录。爱发电回了怪东西算没查成，会照常提醒。
- 退回旧备份、换主密钥以后，不会重发私信，也不会把撤下的放回去。
- 加的时候可以不写金额；在别处撤掉的能重新加。

多了两张表和三列，升级时自动加，没有别的步骤。能退回 0.1.0。

### 0.1.0

第一版，没有升级步骤。

## 动手改

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[怎么测](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [怎么发版](https://github.com/eavekit/eavekit/blob/main/docs/release.md)

许可证：[Apache-2.0](LICENSE)。赞助卡上的字体 Fusion Pixel 另按 SIL OFL 1.1，见 [letters.txt](eavekit_sponsor/letters.txt)。
