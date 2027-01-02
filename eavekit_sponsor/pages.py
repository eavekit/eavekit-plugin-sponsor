"""谢礼页的 HTML。不带脚本，不引外面的东西，手机上点开就能看。"""
from base64 import b64encode
from html import escape
from pathlib import Path

from eavekit import i18n

from . import card
from .cards import NOBODY
from .text import T

POLICY = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
STYLE = (Path(__file__).parent / "gift.css").read_text("utf-8")


say = i18n.local  # 换成看页面的人用的语言


def _title(text: str, gold: bool = False) -> str:
    """像素字的标题，有画不出来的字就用普通字。"""
    png, wide = card.title(text, gold)
    times = 4 if gold else 2
    return f'<img src="data:image/png;base64,{b64encode(png).decode()}" alt="{escape(text)}" width="{wide * times}" height="{14 * times}">' if png else escape(text)


def _whole(title: str, body: str, more: str = "") -> str:
    return (f'<!doctype html><html lang="{i18n.current()}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex">{more}'
            f"<title>{escape(title)}</title><style>{STYLE}</style><main>{body}</main></html>")


def _size(size: int) -> str:
    return f"{size / (1 << 20):.1f} MB" if size >= 1 << 20 else f"{max(1, size >> 10)} KB"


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
            f'<a class="btn" href="{key}/{one["id"]}.zip">{say(T("gift.all", n=len(one["files"]), size=_size(one["size"])))}</a></section>')


def gift(key: str, got: dict) -> str:
    def big(file: str, name: str, save: str) -> str:
        return (f'<section><h2>{_title(name)}</h2><img class="big" src="{key}/{file}.png" alt="{name}" width="1920" height="1200">'
                f'<a class="btn main" href="{key}/{file}.png" download="{name}.png">{save}</a></section>')

    def wall(kind: str, name: str, full: str, wide: int, high: int) -> str:
        return (f'<div><img class="big" src="{key}/{kind}.png" alt="{full}" width="{wide}" height="{high}" loading="lazy">'
                f'<a class="btn" href="{key}/{kind}.png" download="{full}.png">{name}</a></div>')

    again, name = got["many"] > 1, say(T("named.nobody")) if got["name"] == NOBODY else got["name"]
    mine = big("card", say(T("named.card")), say(T("gift.card.save"))) if got["card"] else ""
    pair = wall("phone", say(T("gift.phone")), say(T("gift.phone.wall")), 1440, 3120) + wall("desk", say(T("gift.desk")), say(T("gift.desk.wall")), 3840, 2160)
    walls = f'<section><h2>{_title(say(T("gift.walls")))}</h2><div class="duo">{pair}</div></section>' if got["wall"] else ""
    by = f'<p class="quiet">{escape(got["by"])}</p>' if got["by"] else ""
    said = f'<section class="say">{escape(got["words"])}{by}</section>' if got["words"] else ""
    post = "".join(f"<li>{escape(x)}</li>" for x in got["post"])
    said += f'<section><h2>{_title(say(T("gift.post")))}</h2><ul>{post}</ul><p class="quiet">{say(T("gift.address"))}</p></section>' if post else ""
    fresh = "".join(_set(key, x) for x in got["new"])
    fresh = f'<section><p class="quiet">{say(T("gift.fresh"))}</p>{fresh}</section>' if fresh else ""
    first = "".join(_set(key, x) for x in got["sets"])
    old = "".join(f'<h3>{x["month"]}</h3>{_set(key, x)}' for x in got["old"])
    if again:  # 续费的先看新东西，以前拿过的收起来。没有新东西就摊开
        new = (big("year", say(T("gift.year")), say(T("gift.year.save"))) if got["years"] else "") + fresh
        body = f'{new}{said}<details{"" if new else " open"}><summary>{say(T("gift.before"))}</summary>{mine}{walls}{first}</details>'
    else:
        body = mine + said + walls + fresh + first
    old = f'<details><summary>{say(T("gift.old"))}</summary>{old}</details>' if old else ""
    when = say(T("gift.nth", n=got["many"])) if again else got["day"]
    return _whole(say(T("gift.thanks")), f'<header><h1>{_title(name, True)}</h1><p>{when}</p></header>{body}{old}'
                  f'<footer><p>{say(T("gift.keep"))}</p><p>{say(T("gift.not"))} <a href="find">{say(T("gift.own"))}</a></p></footer>')


def waiting(tired: bool = False) -> str:
    """tired 是等了很久还查不到，不再自己刷新。"""
    if tired:
        return _whole(say(T("wait.tired")), f'<header><h1>{_title(say(T("wait.tired")), True)}</h1><p>{say(T("wait.paid"))}</p></header>'
                      f'<footer><a href="find">{say(T("open.number"))}</a></footer>')
    return _whole(say(T("wait.title")), f'<header><h1>{_title(say(T("wait.title")), True)}</h1><p>{say(T("wait.about"))}</p></header>'
                  f'<footer><a href="find">{say(T("open.number"))}</a></footer>',
                  '<meta http-equiv="refresh" content="15">')


def find(why: str = "") -> str:
    bad = f'<p class="bad" role="alert">{escape(say(why))}</p>' if why else ""
    return _whole(say(T("find.title")), f'<header><h1>{_title(say(T("find.title")), True)}</h1><p>{say(T("find.about"))}</p></header>'
                  '<form method="post" action="find">'
                  f'<label>{say(T("find.number"))}<input name="number" inputmode="numeric" autocomplete="off" maxlength="60" required></label>'
                  f'{bad}<button class="btn main">{say(T("find.go"))}</button></form>')


def lost(why: str) -> str:
    why = say(why)
    return _whole(why, f'<header><h1>{_title(why, True)}</h1></header><footer><a href="find">{say(T("open.number"))}</a></footer>')
