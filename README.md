<img src="docs/banner.svg" width="100%" alt="赞助名单：谁点了一盏灯，记得写上名字">

# 赞助名单

简体中文 | [English](README.en.md)

[![版本](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-sponsor?label=%E7%89%88%E6%9C%AC)](https://github.com/eavekit/eavekit-plugin-sponsor/releases/latest)
[![测试](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-sponsor/check.yml?event=pull_request&label=%E6%B5%8B%E8%AF%95)](https://github.com/eavekit/eavekit-plugin-sponsor/actions/workflows/check.yml)
[![框架](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-sponsor%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=%E6%A1%86%E6%9E%B6&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-sponsor%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![许可证](https://img.shields.io/github/license/eavekit/eavekit-plugin-sponsor?label=%E8%AE%B8%E5%8F%AF%E8%AF%81)](LICENSE)

同步爱发电赞助，确认后加入网站赞助名单。

## 做什么

- 每 10 分钟查询一次爱发电，留言中写有“名单：小明”的，自动填好名称、金额和日期，等待确认。
- 没有填写名称时，按“未填写名称时的处理方式”处理：“不公开”（默认，不加入名单，也不读取昵称；启用感谢卡并达到金额时，生成感谢卡才读取昵称，只提供给本人）、“等我点”（填好爱发电昵称，等待确认）、“用爱发电昵称”（直接使用）。写有“不公开”的一律忽略，关键词可以修改。
- 留言中除名称外还有其他内容时，等待人工确认，不推测对方是否愿意公开。
- 页面根据当前设置生成一段说明，可以复制到爱发电，保持两边一致。
- 名称中含有网址或不可见字符时不能加入。疑似联系方式、含有需人工确认的关键词、与名单重名，以及留言中有其他内容时，会显示标记。
- 加入名单时使用发布插件的队列，与在后台编辑资料相同。加入后可以移除，也可以不显示金额。
- 启用“自动加入名单”后，没有异常的赞助自动加入，有异常的仍等待确认。
- “测试连接”逐项检查 user_id、Token、接口地址、赞助起始日期、名单文件和感谢卡地址，未通过时说明修改方法。只读取，不修改，也不发送私信。
- “预览感谢卡”在修改名称和落款时立即显示效果，与实际发送的一致。没有填写设置时也可以使用，不保存也不发送。
- 填写“谢礼页方案”后，付款时爱发电立即回复一条链接，打开即为赞助者自己的页面：写有名称的感谢卡和壁纸、按档位提供的图片、站长的留言。续费使用同一个页面，增加当月的新图，满一年增加周年卡，无需手动处理。
- 没有收到链接的赞助者（自选金额、以前的赞助者、链接丢失），可以用爱发电的订单号打开自己的页面。
- 不使用谢礼页时，填写“感谢卡起始日期”后，达到“谢礼档位”中感谢卡金额的（默认每月 5 元）自动生成感谢卡，并将链接私信给对方。每笔赞助只发送一张，发送失败时停止并等待处理，不自动重发。写有“不公开”的也会发送，感谢卡只提供给本人。
- 界面支持简体中文和英文。

不支持：接收爱发电的推送。只由插件主动查询，因此无需对外开放接口，也不会被冒充。

## 安装和开关

需要协议 0.1、框架 0.1.33，支持 SQLite、PostgreSQL、MySQL 和 MariaDB，创建插件时无需参数。站点每分钟调用一次 `kit.run_tasks(db)`。

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Safety(), Publish(), Sponsor()])
```

1. 安装发布插件，确认网站仓库可以正常发布。
2. 在爱发电的开发者页面获取 user_id，生成 Token，填入设置。不要将 Token 写进命令或聊天。
3. 填写“赞助起始日期”，不确定时填写今天。包含当天，更早的赞助不获取，按爱发电订单号开头的日期计算。后面两个日期即使更早，也以它为准。
4. 在后台点击“测试连接”，全部通过后点击“立即查询”。
5. 选择“未填写名称时的处理方式”，将赞助名单页上的说明复制到爱发电。修改该设置只影响之后的赞助，以前的赞助者没有看到新说明，仍按不公开处理。
6. 需要谢礼页时，见[启用谢礼页](#启用谢礼页)。只需要私信感谢卡时，先点击“预览感谢卡”查看效果，填写“感谢卡地址前缀”和“感谢卡落款”，再点击“测试连接”和“发送测试感谢卡”，确认收到后填写“感谢卡起始日期”。

“名单：小明”中的“名单”也可以写成“名字”“昵称”或“署名”，需要写在一行的开头。

安装了插件管理的站点，在后台安装后即可使用。自行接入页面时：

```js
import sponsor from 'eavekit-sponsor-web/page.js'
```

将 `sponsor(host)` 放进 `createKit` 的 `plugins`。

每次启动后的第一次查询，插件都按可能恢复过旧备份或更换过主密钥处理：此前的订单和等待发送的内容都暂停并等待核对，不自动加入名单，也不自动发送感谢卡。停止运行半小时以上时也一样。因此，重启前后几分钟内的新赞助需要手动确认。

停用：

- 谢礼页：移除“谢礼页方案”中的所有方案，再到爱发电删除随机回复中的链接。已有赞助者的页面仍可打开。
- 感谢卡：清空“感谢卡起始日期”。已发送的感谢卡仍可打开。
- 插件：清空 Token 后不再查询；或从清单中移除插件，然后重启。

### 启用谢礼页

1. 填写“感谢卡地址前缀”和“感谢卡落款”。使用专属域名时，按[使用专属域名](#使用专属域名)配置网关。
2. 在赞助名单页的“谢礼页方案”中逐条添加方案 ID，即方案赞助链接中 `plan_id=` 后的 32 位字符。站点没有提供 `host.saveSetting` 时，在设置“谢礼页方案”中填写，多个用逗号分隔。
3. 点击“测试连接”，“谢礼页方案”和“感谢卡地址”都需要通过。这一步只读取，不修改方案。
4. 每个方案点击一次“补充 20 条”。只在方案的随机回复末尾追加，不覆盖，也不修改固定的自动回复。写入前先读取，读取失败时不写入，写入后再次读取核对。也可以使用“复制 20 条”自行粘贴。
5. 在“谢礼档位”中填写每月金额和对应的内容，例如 `5 感谢卡, 15 名字壁纸, 39 每年一次明信片和贴纸, 88 灯笼`。“感谢卡”“名字壁纸”“灯笼”自动提供，灯笼写入网站的名单；其他内容视为需要寄送的物品，显示在谢礼页上，并提示对方在爱发电填写收货地址。插件不接收也不保存地址，是否寄出需要自行记录。修改档位后，以前的赞助者也按新档位显示，灯笼只影响修改之后的赞助。
6. 上传各档位的图片，按“每月金额”区分。标题、金额和月份都相同的为一组，填写了月份的只提供给当月有赞助的人。
7. 用最便宜的方案实际付款一次，完整测试流程，再启用“自动补充谢礼页链接”。
8. 点击“复制订单号入口”，将地址放到赞助页和爱发电的简介中。

使用说明：

- 名称只取自留言，没有填写时显示“路过的人”。有异常的先显示“路过的人”，在后台确认后更新。页面不显示金额。图片发送后无法阻止对方转发。
- 自动补充核对不一致时停止并提醒，同时保留追加前的内容。点击“检查自动回复”，确认无误后继续补充。
- 爱发电的文档没有说明以下情况，需要实际付款才能确认：自动续费时是否回复新链接（不回复也不影响，原链接会增加新图），以及是否会将同一条链接发给两个人。出现后一种情况时，页面属于先使用的人，另一人标记为“需要手动发送”，也可以用订单号打开自己的页面。
- 恢复旧备份后，已撤销的感谢卡重新可用，在后台修改过的名称恢复为留言中的名称，自动补充会多追加一批。更换主密钥后，旧链接仍可打开，但名称变为“路过的人”，续费也不再合并到原来的页面。
- 上传的图片保存在数据库中，每次备份都会包含。
- 用订单号打开页面时，每个地址 10 分钟内最多尝试 8 次，所有人合计 100 次。填写错误、未付款和不存在的订单显示相同的提示。

### 使用专属域名

在该域名的 nginx 中加入下面的配置，将 `admin.example.com` 和端口替换为自己的，再将“感谢卡地址前缀”改为 `https://thanks.example.com/card`。只开放谢礼页和感谢卡，不暴露后台的其他地址，以前发送的链接仍可打开。

不要省略 `X-Real-IP`，订单号的尝试次数按它计算。也不要省略限速，生成图片和打包占用较多处理器资源，没有限速时，一条链接就可能拖慢后台。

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

### 名单文件

写在 `people` 下，不修改其他内容和注释：

```yaml
people:
  - { name: '小明', date: 2026-01-31, amount: '5.00', way: 爱发电 }
```

填写“谢礼页方案”后，按月均达到“谢礼档位”中“灯笼”档位的，增加 `lantern: true`，网站可以据此显示灯笼。选择不显示金额的不写入。每笔赞助一条，续费时新增一条，由网站按名称合并。

## 依赖

- 要一起装：[安全防护](https://github.com/eavekit/eavekit-plugin-safety) 0.1.x、[发布](https://github.com/eavekit/eavekit-plugin-publish) 0.2.x。站点自行提供 `vault` 时，在 `site.toml` 中写明替代：

```toml
[replace]
"eavekit/eavekit-plugin-safety" = "site"
```

- 必需：能力 `vault`，用于加密留言、昵称和对方的编号，以及计算订单号和编号的指纹。用途为 `sponsor.note`、`sponsor.nick`、`sponsor.card`、`sponsor.who`、`sponsor.order`、`sponsor.key`、`sponsor.sample`、`sponsor.link` 和 `sponsor.before`。
- 必需：能力 `content`，用于读写名单文件；站点的 `step_up`，修改爱发电方案前重新验证身份。
- 提供给其他插件：在 `monitor.checks` 中报告约一小时持续无法查询爱发电、感谢卡发送失败、谢礼页链接即将用完和补充失败；在 `menu.badge` 中提供待确认的赞助数量。
- 外部连接：连接爱发电的[接口](https://afdian.com/p/9c65d9cc617011ed81c352540025c377)，查询订单、赞助者、随机回复和方案，无法连接时等待下一次。只有两种操作会修改内容：在方案的随机回复末尾追加链接，需要手动点击或启用自动补充；发送私信，只在填写了“感谢卡起始日期”并且没有使用谢礼页时进行。私信只支持文字，因此发送的是链接。发送失败时后台会提醒，可以点击“复制私信”自行发送。
- 感谢卡使用 [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font) 像素字体，许可证为 SIL OFL 1.1，随安装包提供。生成图片只使用标准库，无需安装其他包。

## 设置

| 键 | 名称 | 默认 | 说明 |
|---|---|---|---|
| `sponsor_user` | 爱发电的 user_id | 空 | 在爱发电的开发者页面获取 |
| `sponsor_token` | 爱发电的 Token | 空 | 在爱发电的开发者页面生成，加密保存 |
| `sponsor_since` | 赞助起始日期 | 空 | 必填，格式为 2026-01-31。只获取此日期及之后的赞助，按北京时间计算；留空则不查询 |
| `sponsor_auto` | 自动加入名单 | 关 | 关闭时所有赞助都需手动确认；启用后，无异常的自动加入，待处理的也会一并加入 |
| `sponsor_blank` | 未填写名称时的处理方式 | 不公开 | “不公开”“等我点”“用爱发电昵称”选一个，仅对之后的赞助生效 |
| `sponsor_hide` | 不公开关键词 | 见代码 | 留言与关键词完全一致时自动忽略，多个用逗号分隔 |
| `sponsor_words` | 需人工确认的关键词 | 见代码 | 名称包含这些关键词时不自动加入，多个用逗号分隔 |
| `sponsor_card` | 感谢卡起始日期 | 空 | 留空则不发私信。此日期及之后达到金额的，自动生成感谢卡并私信发送。填写“谢礼页方案”后不再发送 |
| `sponsor_card_at` | 感谢卡地址前缀 | 空 | 仅在使用感谢卡或谢礼页时需要填写。填写后台地址，或专属地址，例如 `https://thanks.example.com/card`，见[使用专属域名](#使用专属域名) |
| `sponsor_card_plan` | 谢礼页方案 | 空 | 填写方案 ID，多个用逗号分隔，也可在赞助名单页逐条添加和移除。以前填写的赞助链接仍可使用。付款后由爱发电自动回复谢礼页链接 |
| `sponsor_card_fill` | 自动补充谢礼页链接 | 关 | 启用后，某个方案少于 5 条时自动追加 20 条，不更改原有内容，每次都有操作记录 |
| `sponsor_card_tiers` | 谢礼档位 | 5 感谢卡, 15 名字壁纸, 88 灯笼 | 每项写每月金额和内容，多个用逗号分隔，见[启用谢礼页](#启用谢礼页) |
| `sponsor_card_page` | 谢礼页留言 | 谢谢你的支持。 | 显示在谢礼页上，留空则不显示 |
| `sponsor_card_by` | 感谢卡落款 | 空 | 显示在日期之后，最多 12 个汉字，超出部分截去；留空则只显示日期 |
| `sponsor_card_words` | 感谢卡私信内容 | 见代码 | 链接附加在末尾 |
| `sponsor_file` | 名单文件 | `data/sponsor.yml` | 在网站仓库中的位置，发布插件的 `publish_paths` 需要包含该文件 |
| `sponsor_api` | 爱发电的接口地址 | `https://afdian.com` | 仅在爱发电更换域名时修改 |

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `sponsor:manage` | 管理新赞助、赞助名单和感谢卡 | 站长 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /admin/sponsor` | `sponsor:manage` | 返回待确认的赞助、最近加入的 20 位、感谢卡、尚未填写的设置和上次查询结果；`plan_wrong` 是“谢礼页方案”中格式错误的项 |
| `POST /admin/sponsor/fetch` | `sponsor:manage` | 立即查询，失败时返回 502 和原因 |
| `POST /admin/sponsor/{oid}/add` | `sponsor:manage` | 加入名单，名称放在请求体的 `name` 中，可以修改；`amount` 为 `false` 时不显示金额 |
| `POST /admin/sponsor/{oid}/skip` | `sponsor:manage` | 忽略 |
| `POST /admin/sponsor/{oid}/down` | `sponsor:manage` | 从名单中移除 |
| `POST /admin/sponsor/{oid}/again` | `sponsor:manage` | 按原来的内容重新加入已从名单中消失的赞助 |
| `POST /admin/sponsor/check` | `sponsor:manage` | 测试连接，逐项返回结果和原因，并附带一张十几分钟后失效的测试卡片 |
| `POST /admin/sponsor/card/preview` | `sponsor:manage` | 按 `name` 和 `by` 生成感谢卡，图片以 base64 放在 `png` 中，不保存也不发送 |
| `POST /admin/sponsor/links/check` | `sponsor:manage` | 读取各个方案，返回随机回复中剩余的谢礼页链接数量，不修改方案 |
| `POST /admin/sponsor/links` | `sponsor:manage` | 为 `plan` 生成 20 条空链接，用于自行粘贴 |
| `POST /admin/sponsor/links/fill` | `sponsor:manage` | 在 `plan` 的随机回复末尾追加 20 条，需要重新验证身份 |
| `POST /admin/sponsor/gifts` | `sponsor:manage` | 为谢礼页上传图片，以 base64 放在 `data` 中，最大 3 MB |
| `POST /admin/sponsor/gifts/{gid}/delete` | `sponsor:manage` | 删除一组图片 |
| `POST /admin/sponsor/card/try` | `sponsor:manage` | 向自己的爱发电账号发送测试感谢卡 |
| `POST /admin/sponsor/card/{cid}/send` | `sponsor:manage` | 发送感谢卡，名称放在 `name` 中，失败时返回 502 和原因 |
| `POST /admin/sponsor/card/{cid}/done` | `sponsor:manage` | 标记为已自行发送 |
| `POST /admin/sponsor/card/{cid}/drop` | `sponsor:manage` | 撤销感谢卡，链接不再可用 |
| `GET /sponsor/card/find` | 公开 | 返回用订单号打开谢礼页的表单 |
| `POST /sponsor/card/find` | 公开 | 核对表单中的 `number`，正确时跳转到对应的谢礼页，限制尝试次数 |
| `GET /sponsor/card/{key}` | 公开，凭地址中的 22 个随机字符 | 返回赞助者的谢礼页 |
| `GET /sponsor/card/{key}/{what}` | 公开，凭地址中的 22 个随机字符 | 返回谢礼页中的图片或一组图片的压缩包，只提供该赞助者可以获得的内容 |
| `GET /sponsor/card/{key}.png` | 公开，凭地址中的 22 个随机字符 | 返回感谢卡，不允许搜索引擎收录 |

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `sponsor_orders` | 获取到的赞助：日期、金额、留言、昵称和处理结果 | 有。留言和昵称已加密，处理后清空；加入名单的名称保留，移除后清空 |
| `sponsor_cards` | 感谢卡和谢礼页：日期、金额、月数、名称、收件人和发送结果 | 有。名称和收件人已加密；收件人在发送后清空，名称在撤销感谢卡后清空 |
| `sponsor_links` | 已放入方案、尚未使用的空链接 | 没有 |
| `sponsor_gifts` | 上传到谢礼页的图片，合计最多 60 MB | 没有 |
| `sponsor_pulse` | 查询进度，只有一行，用于识别是否恢复过备份或更换过主密钥；补充失败时，保存追加前的方案内容，已加密 | 没有 |

订单号和用户编号只保存指纹，用于识别重复订单和以前的赞助者，续费时据此打开同一个页面。需要发送感谢卡时才加密保存编号，发送后清空。发送失败时保留爱发电返回的说明，并先隐藏其中的账号和 Token。读取到的收件人、电话和地址立即丢弃。以上内容都不写入日志。

## 停用和移除

停用后不再查询，已加入名单的不受影响，已发送的感谢卡和谢礼页无法打开。

不再使用时，先到爱发电删除随机回复中的链接，备份后删除 `sponsor_orders`、`sponsor_cards`、`sponsor_links`、`sponsor_gifts`、`sponsor_pulse` 五张表，再到爱发电的开发者页面重新生成 Token，使旧的失效。

## 升级记录

### 0.3.3

各版本的更新内容、升级方法和能否回退，见 [CHANGELOG.md](CHANGELOG.md)。

## 开发

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[测试方法](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [发版方法](https://github.com/eavekit/eavekit/blob/main/docs/release.md)

## 许可证

[Apache-2.0](LICENSE)

赞助卡上的字体 Fusion Pixel 使用 SIL OFL 1.1，见 [letters.txt](eavekit_sponsor/letters.txt)。
