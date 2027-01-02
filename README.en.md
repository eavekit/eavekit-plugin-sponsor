<img src="docs/banner.svg" width="100%" alt="Sponsors: whoever lit a lamp, remember to write down their name">

# Sponsors

[简体中文](README.md) | English

[![Version](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-sponsor?label=Version)](https://github.com/eavekit/eavekit-plugin-sponsor/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-sponsor/check.yml?event=pull_request&label=Tests)](https://github.com/eavekit/eavekit-plugin-sponsor/actions/workflows/check.yml)
[![Framework](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-sponsor%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=Framework&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-sponsor%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![License](https://img.shields.io/github/license/eavekit/eavekit-plugin-sponsor?label=License)](LICENSE)

Syncs sponsorships from Afdian (爱发电), a Chinese sponsorship platform, and adds them to your site's sponsor list once you confirm.

## What it does

- Checks Afdian every 10 minutes. If a message says “名单：小明” (“List: Alex”), the name, amount and date are filled in and wait for you to confirm.
- Without a name, it follows “When no name is given”: “Keep private” (the default: not listed, and the nickname isn't read. If thank-you cards are on and the amount is high enough, the nickname is read only when the card is made and is shown only to that sponsor), “Wait for my review” (fills in the Afdian nickname and waits for you to confirm), or “Use the Afdian nickname” (uses it directly). Messages that say “不公开” (“keep private”) are always ignored. You can change these words.
- If a message has anything besides the name, it waits for you to confirm. It doesn't guess whether someone wants to be public.
- The page writes a note based on your current settings that you can copy to Afdian, so that both say the same.
- Names with web addresses or invisible characters can't be added. Possible contact details, words that need your review, names already on the list and messages with other content are marked.
- Adding to the list uses the Publish plugin's queue, just like editing site data in the admin panel. Afterwards you can remove an entry or hide its amount.
- With “Add to the list automatically” on, sponsorships with nothing unusual are added on their own, and the rest still wait for you.
- “Test connection” checks the user_id, token, API address, sponsorship start date, list file and thank-you card address one by one, and says how to fix what fails. It only reads, changes nothing and sends no messages.
- “Preview thank-you card” shows the effect right away as you change the name and signature, exactly as it would be sent. It works before any settings are filled in, and nothing is saved or sent.
- Once you fill in “Thank-you page plans”, Afdian replies with a link as soon as someone pays. It opens that sponsor's own page, with a thank-you card and wallpaper bearing their name, the images for their tier and your message. Renewals use the same page and add that month's new images, and after a year an anniversary card, with nothing for you to do.
- Sponsors without a link (custom amounts, earlier sponsors, lost links) can open their page with their Afdian order number.
- If you don't use thank-you pages, fill in “Thank-you card start date”. Anyone who reaches the amount for a thank-you card in “Reward tiers” (5 yuan a month by default) gets a card, with the link sent in a private message. Only one is sent for each sponsorship. If sending fails, it stops and waits for you instead of sending again. People who wrote “不公开” get one too, because the card is shown only to them.
- Available in Simplified Chinese and English.

It doesn't receive pushes from Afdian. The plugin only asks, so no route has to be open to the outside and nobody can pretend to be Afdian.

## Install and turn on

Requires protocol 0.1 and framework 0.1.33. Supports SQLite, PostgreSQL, MySQL and MariaDB. Creating the plugin takes no arguments. Have your site call `kit.run_tasks(db)` every minute.

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Safety(), Publish(), Sponsor()])
```

1. Install the Publish plugin and make sure it can publish to your site's repository.
2. Get your user_id and create a token on Afdian's developer page, and enter them in settings. Don't put the token in commands or chats.
3. Fill in “Sponsorship start date”. If you're not sure, use today. That day is included and earlier sponsorships aren't fetched, going by the date at the start of the Afdian order number. It also applies if the two dates further below are earlier.
4. Click “Test connection” in the admin panel. Once everything passes, click “Check now”.
5. Choose “When no name is given”, and copy the note on the Sponsors page to Afdian. Changing this setting affects only later sponsorships. Earlier sponsors haven't seen the new note, so they're still kept private.
6. For thank-you pages, see [Turn on thank-you pages](#turn-on-thank-you-pages). If you only want to send thank-you cards by private message, first click “Preview thank-you card” to see how they look, and fill in “Thank-you card URL prefix” and “Thank-you card signature”. Then click “Test connection” and “Send test card”. Once the card arrives, fill in “Thank-you card start date”.

Instead of “名单” in “名单：小明”, people can also write “名字”, “昵称” or “署名” (“name”, “nickname”, “signature”). It has to be at the start of a line.

On a site with Plugin Manager, install it from the admin panel and it's ready to use. To add the page yourself:

```js
import sponsor from 'eavekit-sponsor-web/page.js'
```

Put `sponsor(host)` in the `plugins` of `createKit`.

The first time it checks after every start, the plugin assumes that an old backup may have been restored or the master key changed: earlier orders and anything waiting to be sent are paused for you to check, nothing is added to the list automatically, and no thank-you cards are sent automatically. The same happens after it hasn't run for half an hour or more. So new sponsorships within a few minutes of a restart need you to confirm them.

To stop using it:

- Thank-you pages: remove all plans under “Thank-you page plans”, then delete the links in the random replies on Afdian. Existing sponsors can still open their pages.
- Thank-you cards: clear “Thank-you card start date”. Cards already sent can still be opened.
- The plugin: clear the token and it no longer checks. Or remove the plugin from the list and restart.

### Turn on thank-you pages

1. Fill in “Thank-you card URL prefix” and “Thank-you card signature”. To use a separate domain, set up your gateway as described in [Use a separate domain](#use-a-separate-domain).
2. Under “Thank-you page plans” on the Sponsors page, add your plan IDs one by one. A plan ID is the 32 characters after `plan_id=` in the plan's sponsorship link. If your site doesn't provide `host.saveSetting`, enter them in the “Thank-you page plans” setting, separated by commas.
3. Click “Test connection”. “Thank-you page plans” and “Thank-you card URL” both have to pass. This step only reads and doesn't change the plans.
4. Click “Add 20 links” once for each plan. They're only added to the end of the plan's random replies. Nothing is overwritten, and the fixed automatic reply isn't changed. It reads first, writes nothing if reading fails, and reads again afterwards to check. You can also use “Copy 20 links” and paste them yourself.
5. In “Reward tiers”, write each monthly amount and what it includes, for example `5 感谢卡, 15 名字壁纸, 39 yearly postcard and stickers, 88 灯笼`. Three rewards are provided automatically and have to be written in Chinese exactly like this: “感谢卡” (thank-you card), “名字壁纸” (name wallpaper) and “灯笼” (lantern, which is written to your site's list). Anything else counts as something to send by post. It's shown on the thank-you page, which asks the sponsor to enter their delivery address on Afdian. The plugin neither receives nor stores addresses, so keep track of what you've sent yourself. If you change the tiers, earlier sponsors see the new ones too, except that the lantern affects only sponsorships after the change.
6. Upload images for each tier by monthly amount. Images with the same title, amount and month form a set. Those with a month go only to people who sponsored in that month.
7. Really pay for your cheapest plan once to test everything from start to finish, then turn on “Add thank-you page links automatically”.
8. Click “Copy order number link” and put the address on your sponsor page and in your Afdian profile.

Good to know:

- Names come only from messages. Without one, “A kind passerby” is shown. If something is unusual, “A kind passerby” is shown until you confirm the name in the admin panel. The page doesn't show the amount. Once images are sent, you can't stop people from passing them on.
- If links added automatically don't match when checked, it stops and tells you, and keeps what was there before. Click “Check automatic replies”, and continue once you're sure it's right.
- Afdian's documentation doesn't say the following, so only real payments can tell: whether an automatic renewal gets a new link (if not, no harm done, because the original link gets the new images), and whether the same link could go to two people. In that case, the page belongs to whoever used it first. The other person is marked “Send manually” and can also open their own page with their order number.
- After you restore an old backup, revoked cards work again, names you changed in the admin panel go back to those in the messages, and an extra batch of links is added automatically. After you change the master key, old links still open, but the name becomes “A kind passerby” and renewals no longer go to the original page.
- Uploaded images are stored in the database and included in every backup.
- To open a page with an order number, each address can try up to 8 times in 10 minutes, and everyone together 100 times. Wrong, unpaid and nonexistent orders all show the same message.

### Use a separate domain

Add the configuration below to nginx for that domain. Replace `admin.example.com` and the port with your own, then change “Thank-you card URL prefix” to `https://thanks.example.com/card`. It opens only the thank-you pages and cards and doesn't expose the admin panel's other addresses. Links you sent before still work.

Don't leave out `X-Real-IP`, because attempts with order numbers are counted by it. Don't leave out the rate limits either. Making images and packing them takes a lot of CPU, and without limits a single link could slow down the admin panel.

```nginx
# outside server
limit_req_zone $binary_remote_addr zone=thanks_page:1m rate=20r/s;
limit_req_zone $binary_remote_addr zone=thanks_draw:1m rate=3r/s;
limit_conn_zone $binary_remote_addr zone=thanks_one:1m;
limit_conn_zone $server_name zone=thanks_all:1m;
limit_req_status 429;
limit_conn_status 429;

# inside server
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

### List file

Written under `people`, without changing anything else or any comments. `way: 爱发电` means it came through Afdian:

```yaml
people:
  - { name: 'Alex', date: 2026-01-31, amount: '5.00', way: 爱发电 }
```

Once “Thank-you page plans” is filled in, anyone whose monthly average reaches the `灯笼` tier in “Reward tiers” also gets `lantern: true`, which your site can use to show a lantern. It isn't written for those whose amount is hidden. There's one entry for each sponsorship, and renewals add another. Your site merges them by name.

## Dependencies

- Install together with: [Safeguards](https://github.com/eavekit/eavekit-plugin-safety) 0.1.x and [Publish](https://github.com/eavekit/eavekit-plugin-publish) 0.2.x. If your site provides `vault` itself, say so in `site.toml`:

```toml
[replace]
"eavekit/eavekit-plugin-safety" = "site"
```

- Required: the `vault` capability, to encrypt messages, nicknames and sponsors' IDs, and to calculate fingerprints of order numbers and IDs. The purposes are `sponsor.note`, `sponsor.nick`, `sponsor.card`, `sponsor.who`, `sponsor.order`, `sponsor.key`, `sponsor.sample`, `sponsor.link` and `sponsor.before`.
- Required: the `content` capability, to read and write the list file, and the site's `step_up`, to verify identity again before changing plans on Afdian.
- For other plugins: `monitor.checks` reports when Afdian hasn't been reachable for about an hour, a thank-you card couldn't be sent, thank-you page links are running out or couldn't be added. `menu.badge` has the number of sponsorships waiting for you.
- Outside connections: connects to Afdian's [API](https://afdian.com/p/9c65d9cc617011ed81c352540025c377) to look up orders, sponsors, random replies and plans. If it can't be reached, it waits for the next time. Only two actions change anything: adding links to the end of a plan's random replies, which you have to click or turn on, and sending private messages, which happens only if “Thank-you card start date” is filled in and thank-you pages aren't used. Private messages can only contain text, so a link is sent. If sending fails, the admin panel tells you, and you can click “Copy message” and send it yourself.
- Thank-you cards use the pixel font [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font), licensed under SIL OFL 1.1 and included in the package. Images are made with only the standard library, and no other package is needed.

## Settings

| Key | Name | Default | Description |
|---|---|---|---|
| `sponsor_user` | Afdian user_id | Empty | On Afdian's developer page |
| `sponsor_token` | Afdian token | Empty | Create it on Afdian's developer page. Stored encrypted |
| `sponsor_since` | Sponsorship start date | Empty | Required, written like 2026-01-31. Only sponsorships from this date on are fetched, in Beijing time. Nothing is checked if it's empty |
| `sponsor_auto` | Add to the list automatically | Off | When this is off, you confirm every sponsorship. When it's on, those with nothing unusual are added automatically, including ones already waiting |
| `sponsor_blank` | When no name is given | Keep private | One of “Keep private”, “Wait for my review” and “Use the Afdian nickname”. Affects only later sponsorships |
| `sponsor_hide` | Opt-out words | See the code | A sponsorship is ignored when its message is exactly one of these words. Separate with commas |
| `sponsor_words` | Words that need your review | See the code | Names containing these words aren't added automatically. Separate with commas |
| `sponsor_card` | Thank-you card start date | Empty | No private messages are sent if it's empty. From this date on, those who reach the amount get a thank-you card by private message. Not used once “Thank-you page plans” is filled in |
| `sponsor_card_at` | Thank-you card URL prefix | Empty | Only needed for thank-you cards or pages. Enter the admin panel's address, or a separate one such as `https://thanks.example.com/card`. See [Use a separate domain](#use-a-separate-domain) |
| `sponsor_card_plan` | Thank-you page plans | Empty | Plan IDs separated by commas. You can also add and remove them one by one on the Sponsors page. Sponsorship links entered earlier still work. After a payment, Afdian replies automatically with a thank-you page link |
| `sponsor_card_fill` | Add thank-you page links automatically | Off | When a plan has fewer than 5 left, adds 20 without changing what's there. Every time is recorded in the audit log |
| `sponsor_card_tiers` | Reward tiers | 5 thank-you card, 15 name wallpaper, 88 lantern | A monthly amount and a reward in each entry, separated by commas. Write the built-in rewards in Chinese. See [Turn on thank-you pages](#turn-on-thank-you-pages) |
| `sponsor_card_page` | Thank-you page message | “Thank you for your support.” in Chinese | Shown on the thank-you page. Leave blank to hide |
| `sponsor_card_by` | Thank-you card signature | Empty | Shown after the date, up to 12 Chinese characters, with the rest cut off. Only the date is shown if it's empty |
| `sponsor_card_words` | Thank-you card message | See the code | The link is added at the end |
| `sponsor_file` | List file | `data/sponsor.yml` | Where it is in your site's repository. `publish_paths` in the Publish plugin has to include it |
| `sponsor_api` | Afdian API URL | `https://afdian.com` | Change this only if Afdian moves to another domain |

## Permissions

| Key | What it allows | Suggested for |
|---|---|---|
| `sponsor:manage` | Manage new sponsorships, the sponsor list, and thank-you cards | The owner |

## API

| Route | Who can call it | What it does |
|---|---|---|
| `GET /admin/sponsor` | `sponsor:manage` | Returns sponsorships waiting for you, the last 20 added, thank-you cards, settings not yet filled in and the result of the last check. `plan_wrong` lists entries in “Thank-you page plans” with a wrong format |
| `POST /admin/sponsor/fetch` | `sponsor:manage` | Checks now. Returns 502 with the reason if it fails |
| `POST /admin/sponsor/{oid}/add` | `sponsor:manage` | Adds to the list. The name goes in `name` in the request body and can be changed. The amount isn't shown if `amount` is `false` |
| `POST /admin/sponsor/{oid}/skip` | `sponsor:manage` | Ignores it |
| `POST /admin/sponsor/{oid}/down` | `sponsor:manage` | Removes it from the list |
| `POST /admin/sponsor/{oid}/again` | `sponsor:manage` | Adds a sponsorship that has disappeared from the list again, as it was |
| `POST /admin/sponsor/check` | `sponsor:manage` | Tests the connection. Returns the result and reason for each item, with a test card that stops working after some ten minutes |
| `POST /admin/sponsor/card/preview` | `sponsor:manage` | Makes a thank-you card from `name` and `by`. The image is base64 in `png`. Nothing is saved or sent |
| `POST /admin/sponsor/links/check` | `sponsor:manage` | Reads each plan and returns how many thank-you page links are left in its random replies, without changing it |
| `POST /admin/sponsor/links` | `sponsor:manage` | Creates 20 blank links for `plan`, for you to paste |
| `POST /admin/sponsor/links/fill` | `sponsor:manage` | Adds 20 links to the end of the random replies of `plan`. Needs identity verified again |
| `POST /admin/sponsor/gifts` | `sponsor:manage` | Uploads an image for thank-you pages, as base64 in `data`, up to 3 MB |
| `POST /admin/sponsor/gifts/{gid}/delete` | `sponsor:manage` | Deletes a set of images |
| `POST /admin/sponsor/card/try` | `sponsor:manage` | Sends a test card to your own Afdian account |
| `POST /admin/sponsor/card/{cid}/send` | `sponsor:manage` | Sends a thank-you card, with the name in `name`. Returns 502 with the reason if it fails |
| `POST /admin/sponsor/card/{cid}/done` | `sponsor:manage` | Marks it as sent by hand |
| `POST /admin/sponsor/card/{cid}/drop` | `sponsor:manage` | Revokes a thank-you card. Its link stops working |
| `GET /sponsor/card/find` | Public | Returns the form for opening a thank-you page with an order number |
| `POST /sponsor/card/find` | Public | Checks the `number` from the form and redirects to the matching page if it's right. Attempts are limited |
| `GET /sponsor/card/{key}` | Public, with the 22 random characters in the address | Returns the sponsor's thank-you page |
| `GET /sponsor/card/{key}/{what}` | Public, with the 22 random characters in the address | Returns an image from the page or an archive of a set, only what this sponsor is entitled to |
| `GET /sponsor/card/{key}.png` | Public, with the 22 random characters in the address | Returns the thank-you card. Search engines aren't allowed to index it |

## Tables

| Table | What it stores | Personal data |
|---|---|---|
| `sponsor_orders` | Sponsorships fetched: date, amount, message, nickname and what was done | Yes. Messages and nicknames are encrypted and cleared once dealt with. Names added to the list are kept, and cleared when removed |
| `sponsor_cards` | Thank-you cards and pages: date, amount, number of months, name, recipient and whether it was sent | Yes. Names and recipients are encrypted. Recipients are cleared once sent, and names when the card is revoked |
| `sponsor_links` | Blank links added to plans and not yet used | No |
| `sponsor_gifts` | Images uploaded for thank-you pages, up to 60 MB in total | No |
| `sponsor_pulse` | How far checking has got, in a single row, used to notice a restored backup or changed master key. If adding links fails, the plan's earlier content is kept here, encrypted | No |

Order numbers and user IDs are stored only as fingerprints, to recognize repeated orders and earlier sponsors, so that renewals open the same page. An ID is stored encrypted only if a thank-you card has to be sent, and cleared afterwards. If sending fails, Afdian's explanation is kept, with accounts and tokens in it hidden first. Recipients, phone numbers and addresses that are read are dropped right away. None of this is written to the log.

## Disable and remove

After you disable the plugin, it no longer checks. People already on the list aren't affected, and thank-you cards and pages already sent can't be opened.

If you no longer need it, first delete the links in the random replies on Afdian. Then back up and drop the five tables `sponsor_orders`, `sponsor_cards`, `sponsor_links`, `sponsor_gifts` and `sponsor_pulse`. Finally, create a new token on Afdian's developer page, so that the old one stops working.

## Upgrade notes

For what changed in each version, how to upgrade and whether you can roll back, see [CHANGELOG.md](CHANGELOG.md) (Chinese).

## Development

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[Testing](https://github.com/eavekit/eavekit/blob/main/docs/en/test-a-plugin.md) · [Releasing](https://github.com/eavekit/eavekit/blob/main/docs/release.md) (Chinese)

## License

[Apache-2.0](LICENSE)

The font on the thank-you cards, Fusion Pixel, is licensed under SIL OFL 1.1. See [letters.txt](eavekit_sponsor/letters.txt).
