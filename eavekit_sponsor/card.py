"""画感谢卡：底图加几行像素字，放大八倍，出一张 PNG。只用标准库，站点不用另装画图的包。

letters.bin 是 Fusion Pixel 12px 的点阵（SIL OFL 1.1，许可证在 letters.txt），background.bin 是没有字的底图。"""
import struct
import sys
import unicodedata
import zlib
from array import array
from bisect import bisect_left
from functools import lru_cache
from pathlib import Path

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


@lru_cache(1)
def _back() -> bytes:
    """底图的像素，一行行排，一格三个字节。"""
    return zlib.decompress((HERE / "background.bin").read_bytes())


def _type(dots: bytearray, text: str, x: int, y: int, color: bytes, big: int = 1) -> None:
    ink = set()
    for c in text:
        if got := _letter(c):
            ink |= {(x + (i * big) + a, y + (TOP - 1 - j) * big + b) for i, j in got[1] for a in range(big) for b in range(big)}
            x += got[0] * big
    for step, paint in ((1, SHADE), (0, color)):
        for i, j in ink:
            if 0 <= i + step < W and 0 <= j + step < H:
                at = ((j + step) * W + i + step) * 3
                dots[at:at + 3] = paint


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


@lru_cache(16)
def draw(name: str, day: str, by: str = "") -> bytes:
    """day 写成 2026-12-25，不知道是空的。by 是落款，空着就不写。"""
    dots, y = bytearray(_back()), 30
    _type(dots, "谢谢你", 12, 12, PLAIN)
    big, rows = lines(name)
    for row in rows[:ROWS]:
        _type(dots, row, 12, y, NAME, big)
        y += 12 * big + 3
    _type(dots, "和我一起修好了", 12, y + 5, PLAIN)
    _type(dots, "这段屋檐", 12, y + 20, PLAIN)
    _type(dots, signed(day, by), 12, 130, QUIET)
    body = b"".join((b"\0" + b"".join(bytes(dots[at:at + 3]) * TIMES for at in range(y * W * 3, (y + 1) * W * 3, 3))) * TIMES for y in range(H))
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", W * TIMES, H * TIMES, 8, 2, 0, 0, 0)) + _chunk(b"IDAT", zlib.compress(body, 6)) + _chunk(b"IEND", b"")
