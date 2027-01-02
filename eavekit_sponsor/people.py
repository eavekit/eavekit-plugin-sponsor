"""改网站的赞助名单文件，只动 people 下面的一条，别的一个字不碰：注释、空行、引号都留着。

网站把日期当普通文字读，这里也一样，全都当文字。改完再读一遍，和想要的不一样就不交出去。
"""
import re

import yaml
from eavekit import Refuse

from .text import T

KEY, MOST = "people", 200  # 网站的表单最多收 200 位
EMPTY = re.compile(rf"^{KEY}:[ \t]*(?:\[[ \t]*\]|~|null)?[ \t]*(#.*)?$", re.M)
ODD = T("list.odd")


def _load(text: str) -> dict:
    try:
        got = yaml.load(text, yaml.BaseLoader)  # noqa: S506  只有文字、列表和键值
    except yaml.YAMLError:
        raise Refuse(T("list.bad"), 422) from None
    if not isinstance(got, dict | None):
        raise Refuse(ODD, 422)
    return got or {}


def people(text: str) -> list[dict]:
    rows = _load(text).get(KEY)
    if rows in ("", "~", "null", None):  # 键写了，还没有人
        return []
    if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
        raise Refuse(ODD, 422)
    return rows


def _node(text: str) -> yaml.SequenceNode:
    """名单那一段。只认一条一行或几行、以 - 开头的写法。"""
    for key, value in yaml.compose(text, yaml.BaseLoader).value:
        if key.value == KEY and isinstance(value, yaml.SequenceNode) and not value.flow_style:
            return value
    raise Refuse(ODD, 422)


def _end(node: yaml.Node) -> int:
    """真正写到哪里。没用花括号的，后面的空行和注释会算进去，所以看最里面最后一个。"""
    if isinstance(node, yaml.ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    return _end(last[1] if isinstance(last, tuple) else last)


def _span(text: str, node: yaml.Node) -> tuple[int, int]:
    """一条从哪个字到哪个字，整行整行地算。"""
    end = text.find("\n", _end(node))
    return text.rfind("\n", 0, node.start_mark.index) + 1, len(text) if end < 0 else end + 1


def _quoted(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _line(row: dict) -> str:
    """不公开金额的，row 里没有 amount。lantern 是够得上“灯笼”那一档的，网站可以画得特别些。"""
    amount = f", amount: {_quoted(row['amount'])}" if "amount" in row else ""
    return f"- {{ name: {_quoted(row['name'])}, date: {row['date']}{amount}, way: {row['way']}{', lantern: true' if 'lantern' in row else ''} }}\n"


def _checked(text: str, old: dict, rows: list[dict]) -> str:
    want = {**old, KEY: rows}
    if {**(got := _load(text)), KEY: got.get(KEY) or []} != want:
        raise Refuse(ODD, 422)
    return text


def add(text: str, row: dict) -> str:
    """加在最后。"""
    old, rows = _load(text), people(text)
    if len(rows) >= MOST:
        raise Refuse(T("list.full", n=MOST), 409)
    whole = text if text.endswith("\n") or not text else text + "\n"
    if rows:
        last = _node(whole).value[-1]
        start, end = _span(whole, last)
        lead = re.match(r" *", whole[start:])[0]
        new = whole[:end] + lead + _line(row) + whole[end:]
    elif KEY in old:
        new = EMPTY.sub(lambda m: f"{KEY}:{' ' + m[1] if m[1] else ''}\n  {_line(row)}".rstrip("\n"), whole, count=1)
    else:
        new = f"{whole}{KEY}:\n  {_line(row)}"
    return _checked(new, old, [*rows, row])


def find(text: str, row: dict) -> int:
    """在第几条，没有是 -1。一样的有几条时算最后一条。"""
    return max((i for i, x in enumerate(people(text)) if all(x.get(k) == v for k, v in {"amount": None, **row}.items())), default=-1)


def remove(text: str, row: dict) -> str:
    old, rows, at = _load(text), people(text), find(text, row)
    if at < 0:
        raise Refuse(T("list.gone"), 409)
    node = _node(text)
    start, end = _span(text, node.value[at])
    if len(rows) == 1:
        head = text.rfind(f"{KEY}:", 0, node.start_mark.index)
        new = f"{text[:head]}{KEY}: []\n{text[end:]}"
    else:
        new = text[:start] + text[end:]
    return _checked(new, old, rows[:at] + rows[at + 1:])
