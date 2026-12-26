"""谢礼页的 HTML。不带脚本，不引外面的东西，手机上点开就能看。"""
from base64 import b64encode
from html import escape
from pathlib import Path

from . import card

POLICY = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
STYLE = (Path(__file__).parent / "gift.css").read_text("utf-8")


def _title(text: str, gold: bool = False) -> str:
    """像素字的标题，有画不出来的字就用普通字。"""
    png, wide = card.title(text, gold)
    times = 4 if gold else 2
    return f'<img src="data:image/png;base64,{b64encode(png).decode()}" alt="{escape(text)}" width="{wide * times}" height="{14 * times}">' if png else escape(text)


def _whole(title: str, body: str, more: str = "") -> str:
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex">{more}'
            f"<title>{escape(title)}</title><style>{STYLE}</style><main>{body}</main></html>")


def _size(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB" if size >= 100_000 else f"{max(1, size // 1000)} KB"


def _set(key: str, one: dict) -> str:
    """一组图：高的方的四张一排，宽的两张一排，一高一宽就并排，下面是整组下载。"""
    def some(files: list, how: str) -> str:
        out = ""
        for f in files:
            name, kind = f["name"].rsplit(".", 1)
            out += f'<a href="{key}/{f["id"]}.{kind}"><img src="{key}/{f["id"]}.{kind}" alt="{escape(name)}" loading="lazy"></a>'
        return f'<div class="all{how}">{out}</div>' if out else ""
    tall, wide = [f for f in one["files"] if f["ratio"] <= 120], [f for f in one["files"] if f["ratio"] > 120]
    shown = some(tall + wide, " duo") if len(tall) == len(wide) == 1 else some(tall, "") + some(wide, " wide")
    return (f'<section><h2>{_title(one["title"])}</h2>{shown}'
            f'<a class="btn" href="{key}/{one["id"]}.zip">全部下载，{len(one["files"])} 张，{_size(one["size"])}</a></section>')


def gift(key: str, got: dict) -> str:
    def big(file: str, name: str) -> str:
        return (f'<section><h2>{_title(name)}</h2><img class="big" src="{key}/{file}.png" alt="{name}" width="1920" height="1200">'
                f'<a class="btn main" href="{key}/{file}.png" download="{name}.png">保存{name}</a></section>')

    def wall(kind: str, name: str, wide: int, high: int) -> str:
        return (f'<div><img class="big" src="{key}/{kind}.png" alt="{name}壁纸" width="{wide}" height="{high}" loading="lazy">'
                f'<a class="btn" href="{key}/{kind}.png" download="{name}壁纸.png">{name}</a></div>')

    again = got["many"] > 1
    mine = big("card", "感谢卡") if got["card"] else ""
    pair = wall("phone", "手机", 1440, 3120) + wall("desk", "电脑", 3840, 2160)
    walls = f'<section><h2>{_title("写着你名字的壁纸")}</h2><div class="duo">{pair}</div></section>' if got["wall"] else ""
    by = f'<p class="quiet">{escape(got["by"])}</p>' if got["by"] else ""
    said = f'<section class="say">{escape(got["words"])}{by}</section>' if got["words"] else ""
    post = "".join(f"<li>{escape(x)}</li>" for x in got["post"])
    said += f'<section><h2>{_title("寄给你的")}</h2><ul>{post}</ul><p class="quiet">请在爱发电填写收货地址。</p></section>' if post else ""
    fresh = "".join(_set(key, x) for x in got["new"])
    fresh = f'<section><p class="quiet">本月新增</p>{fresh}</section>' if fresh else ""
    first = "".join(_set(key, x) for x in got["sets"])
    old = "".join(f'<h3>{x["month"]}</h3>{_set(key, x)}' for x in got["old"])
    if again:  # 续费的先看新东西，以前拿过的收起来。没有新东西就摊开
        new = (big("year", "周年卡") if got["years"] else "") + fresh
        body = f'{new}{said}<details{"" if new else " open"}><summary>以前的</summary>{mine}{walls}{first}</details>'
    else:
        body = mine + said + walls + fresh + first
    old = f"<details><summary>往月</summary>{old}</details>" if old else ""
    when = f"第 {got['many']} 个月" if again else got["day"]
    return _whole("谢谢你", f'<header><h1>{_title(got["name"], True)}</h1><p>{when}</p></header>{body}{old}'
                  '<footer><p>这个链接只给你，请不要转发。</p><p>不是你的名字？<a href="find">用订单号打开自己的页面</a></p></footer>')


def waiting(tired: bool = False) -> str:
    """tired 是等了很久还查不到，不再自己刷新。"""
    if tired:
        return _whole("暂未查到付款", f'<header><h1>{_title("暂未查到付款", True)}</h1><p>已经付款的，请用订单号打开。</p></header>'
                      '<footer><a href="find">用订单号打开</a></footer>')
    return _whole("正在准备", f'<header><h1>{_title("正在准备", True)}</h1><p>刚付款的话，稍等一会儿，页面会自己打开。</p></header>'
                  '<footer><a href="find">用订单号打开</a></footer>',
                  '<meta http-equiv="refresh" content="15">')


def find(why: str = "") -> str:
    bad = f'<p class="bad" role="alert">{escape(why)}</p>' if why else ""
    return _whole("打开谢礼页", f'<header><h1>{_title("打开谢礼页", True)}</h1><p>在爱发电打开订单，复制订单号。</p></header>'
                  '<form method="post" action="find">'
                  '<label>订单号<input name="number" inputmode="numeric" autocomplete="off" maxlength="60" required></label>'
                  f'{bad}<button class="btn main">打开</button></form>')


def lost(why: str) -> str:
    return _whole(why, f'<header><h1>{_title(why, True)}</h1></header><footer><a href="find">用订单号打开</a></footer>')
