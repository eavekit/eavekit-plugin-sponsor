"""画感谢卡、周年卡、写名字的壁纸和页面上的像素标题：底图加几行像素字，放大，出一张 PNG。只用标准库，站点不用另装画图的包。

letters.bin 是 Fusion Pixel 12px 的点阵（SIL OFL 1.1，许可证在 letters.txt），别的 .bin 是没有字的底图。"""
import struct
import sys
import threading
import unicodedata
import zlib
from array import array
from bisect import bisect_left
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).parent
W, H, TIMES = 240, 150, 8
ROOM, ROWS = 118, 3  # 名字一行最多多宽，小字最多几行
TOP = 10  # 字的基线在这一行字的顶往下几格
SHADE, PLAIN, NAME, QUIET = b"\x0c\x10\x29", b"\xea\xed\xff", b"\xff\xd4\x79", b"\xa5\xb6\xff"


@lru_cache(1)
def _letters() -> tuple[array, array, bytes]:
    raw = zlib.decompress((HERE / "letters.bin").read_bytes())
    many = struct.unpack_from("<I", raw)[0]
    codes, starts = array("I", raw[4:4 + many * 4]), array("I", raw[4 + many * 4:4 + many * 8])
    if sys.byteorder == "big":
        codes.byteswap()
        starts.byteswap()
    return codes, starts, raw[4 + many * 8:]


def _letter(char: str) -> tuple[int, list[tuple[int, int]]] | None:
    """一个字占多宽，哪几格有墨。y 从基线往上数。没有这个字是 None。"""
    codes, starts, data = _letters()
    at = bisect_left(codes, ord(char))
    if at == len(codes) or codes[at] != ord(char):
        return None
    wide, size, top, high = struct.unpack_from("BBbB", data, starts[at])
    dots, spot = [], starts[at] + 4
    for row in range(high):
        bits = int.from_bytes(data[spot + row * size:spot + row * size + size], "big")
        dots += [(x, top - row) for x in range(size * 8) if bits >> (size * 8 - 1 - x) & 1]
    return wide, dots


def tidy(name: str) -> str:
    """去掉表情这些装饰，像素字里没有。"""
    kept = (c for c in unicodedata.normalize("NFC", name) if _letter(c) or unicodedata.category(c) not in ("So", "Sk", "Mn", "Me", "Cf"))
    return " ".join("".join(kept).split())


def lacks(name: str) -> str:
    """画不出来的字，都能画是空的。"""
    return "".join(dict.fromkeys(c for c in name if not _letter(c)))


def _wide(text: str) -> int:
    return sum(got[0] for c in text if (got := _letter(c)))


def lines(name: str) -> tuple[int, list[str]]:
    """放得下就用大字，放不下换小字分行。返回放大几倍和每一行。"""
    if _wide(name) * 2 <= ROOM:
        return 2, [name]
    out = [""]
    for c in name:
        if out[-1] and _wide(out[-1] + c) > ROOM:
            out.append("")
        out[-1] += c
    return 1, out


def fits(name: str) -> bool:
    return len(lines(name)[1]) <= ROWS


def signed(day: str, by: str) -> str:
    """最下面一行：日期和落款。落款太长就截掉后面的，先截到 40 个字再量，误贴一大段也不慢。"""
    line = f"{day.replace('-', '.')} {tidy(by[:40])}".strip()
    while _wide(line) > W - 24:
        line = line[:-1]
    return line


class Scene(NamedTuple):
    file: str  # 没有字的底图，像素一行行排，一格三个字节
    wide: int
    high: int
    times: int  # 一格放大成几个像素


CARD, YEAR = Scene("background.bin", W, H, TIMES), Scene("year.bin", W, H, TIMES)
WALLS = {"phone": Scene("phone.bin", 240, 520, 6), "desk": Scene("desk.bin", 480, 270, 8)}  # 1440×3120 和 3840×2160
YEARS = "一两三四五六七八九十"  # i18n: 画在图上的字，和底图是一套，固定用中文
_one = threading.Lock()  # 一次只画一张，免得几个人一起打开时占满内存


def _ink(text: str, x: int, y: int, big: int = 1) -> set[tuple[int, int]]:
    ink = set()
    for c in text:
        if got := _letter(c):
            ink |= {(x + (i * big) + a, y + (TOP - 1 - j) * big + b) for i, j in got[1] for a in range(big) for b in range(big)}
            x += got[0] * big
    return ink


def _type(dots: bytearray, scene: Scene, text: str, x: int, y: int, color: bytes, big: int = 1) -> None:
    ink = _ink(text, x, y, big)
    for step, paint in ((1, SHADE), (0, color)):
        for i, j in ink:
            if 0 <= i + step < scene.wide and 0 <= j + step < scene.high:
                at = ((j + step) * scene.wide + i + step) * 3
                dots[at:at + 3] = paint


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _png(wide: int, high: int, kind: int, rows: Iterable[bytes]) -> bytes:
    """一行行压，不把整张图放进内存。kind 是 PNG 的颜色种类，2 是 RGB，6 带透明。"""
    pack = zlib.compressobj(6)
    body = b"".join(pack.compress(b"\0" + row) for row in rows) + pack.flush()
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, kind, 0, 0, 0)) + _chunk(b"IDAT", body) + _chunk(b"IEND", b"")


def _paint(scene: Scene, words: list[tuple]) -> bytes:
    """在底图上写几行字，放大，出一张 PNG。words 是（字、横、竖、颜色、放大几倍）。"""
    with _one:
        dots = bytearray(zlib.decompress((HERE / scene.file).read_bytes()))
        for text, x, y, color, big in words:
            _type(dots, scene, text, x, y, color, big)
        size, times = scene.wide * 3, scene.times

        def rows():
            for y in range(scene.high):
                row = b"".join(bytes(dots[at:at + 3]) * times for at in range(y * size, (y + 1) * size, 3))
                yield from (row for _ in range(times))
        return _png(scene.wide * times, scene.high * times, 2, rows())


def _card(scene: Scene, name: str, below: tuple[str, str], day: str, by: str) -> bytes:
    big, rows = lines(name)
    words, y = [("谢谢你", 12, 12, PLAIN, 1)], 30  # i18n: 画在图上
    for row in rows[:ROWS]:
        words.append((row, 12, y, NAME, big))
        y += 12 * big + 3
    return _paint(scene, [*words, (below[0], 12, y + 5, PLAIN, 1), (below[1], 12, y + 20, PLAIN, 1), (signed(day, by), 12, 130, QUIET, 1)])


@lru_cache(8)
def draw(name: str, day: str, by: str = "") -> bytes:
    """day 写成 2026-12-25，不知道是空的。by 是落款，空着就不写。"""
    return _card(CARD, name, ("和我一起修好了", "这段屋檐"), day, by)  # i18n: 画在图上


@lru_cache(4)
def year(name: str, many: int, day: str, by: str = "") -> bytes:
    """满几年的周年卡。"""
    return _card(YEAR, name, ("这盏灯亮了", f"整整{YEARS[many - 1] if many <= len(YEARS) else f' {many} '}年"), day, by)  # i18n: 画在图上


@lru_cache(4)
def wall(kind: str, name: str) -> bytes:
    """写着名字的壁纸，字写在水里。kind 是 phone 或 desk。"""
    scene = WALLS[kind]
    big, rows = lines(name)
    y, words = round(scene.high * (.86 if kind == "phone" else .81)) - 13 * (len(rows) - 1), []
    for row in rows:
        words.append((row, (scene.wide - _wide(row) * big) // 2, y, NAME, big))
        y += 12 * big + 2
    return _paint(scene, [*words, ("点亮了这盏灯", (scene.wide - _wide("点亮了这盏灯")) // 2, y, PLAIN, 1)])  # i18n: 画在图上


@lru_cache(64)
def title(text: str, gold: bool = False) -> tuple[bytes, int]:
    """页面上的像素标题，底是透明的。给出图和宽多少格，高总是 14 格。有画不出来的字就是空的。"""
    if lacks(text) or not (wide := _wide(text)) or wide > 300:
        return b"", 0
    ink = _ink(text, 0, 2)
    color, wide = (NAME if gold else PLAIN) + b"\xff", wide + 1
    return _png(wide, 14, 6, (b"".join(color if (x, y) in ink else b"\0\0\0\0" for x in range(wide)) for y in range(14))), wide
