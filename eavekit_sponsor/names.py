"""从留言里认出名字，看它能不能放到网站上。名字是陌生人写的，这里只挡明显的，拿不准的说出来让人看。"""
import re
import unicodedata

from .text import T

LONG = 20  # 和网站名单的“昵称”一样长
MARK = re.compile(r"^[ \t]*(?:名单|名字|昵称|署名)[ \t]*[:：][ \t]*(.+)", re.MULTILINE)  # i18n: 认中文留言用。要写在一行开头，不然“不要写名字：谢谢”也算
NO = ("不公开", "匿名", "保密", "不用", "不用了", "不要", "不写", "不上", "无", "没有", "算了", "no", "none")  # i18n: 认留言用。默认的不公开写法
# 站长从设置里删掉了，正好写这个的也不自动放
PAIRS = {"「": "」", "“": "”", "『": "』", "《": "》", "【": "】", '"': '"', "'": "'"}
LINK = re.compile(r"https?|www\.|://|[a-z0-9-]\.(?:com|cn|net|org|top|xyz|cc|vip|shop|site|club|io|me|tv|info|link|live|app|ru|tk)\b", re.IGNORECASE)
CONTACT = re.compile(r"微信|扣扣|企鹅号|电话|手机|v信|威信|qq|vx|wx|wechat|telegram|电报")  # i18n: 认名字用


def tidy(name: str) -> str:
    return " ".join(name.split())


def picked(note: str) -> str:
    """写明了要上名单的名字，没写明是空的。留言只是一句话的，不当成名字。"""
    if not (hit := MARK.search(note)):
        return ""
    name = tidy(hit[1])
    return name[1:-1].strip() if len(name) > 2 and PAIRS.get(name[0]) == name[-1] else name


def hides(text: str, ways: list[str]) -> bool:
    """整句就是说好的那几种不公开的写法。"""
    return bool(flat := plain(text)) and flat in {plain(x) for x in ways}


def closed(note: str, ways: list[str]) -> bool:
    """说好的写法：写了“不公开”就不放。"""
    return hides(plain(note).removeprefix("名单"), ways) or (hides(picked(note), ways) and not more(note))  # i18n: 认留言用


def more(note: str) -> bool:
    """除了写明名字的那一行，还有没有别的话。不想公开有太多种说法，认不全，所以有话就给人看，不猜。"""
    return bool(MARK.sub("", note, count=1).strip())


def plain(text: str) -> str:
    """比较用的：全角变半角，不分大小写，去掉夹在中间的空格和符号。"""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def refused(name: str) -> str:
    """一定不能放的，返回原因。人点了也不行。"""
    if not plain(name):
        return T("name.empty")
    if len(name) > LONG:
        return T("name.long", n=LONG)
    if any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp") and c not in "\u200d" for c in name) or sum(unicodedata.category(c) == "Mn" for c in name) > 3:
        return T("name.odd")
    if LINK.search(unicodedata.normalize("NFKC", name)):
        return T("name.link")
    return ""


def doubts(name: str, words: list[str], taken: set[str], ways: list[str]) -> list[str]:
    """要人看一眼的。空的才能自动加。"""
    if why := refused(name):
        return [why]
    flat, out = plain(name), []
    if hides(name, [*ways, *NO]):
        out.append(T("doubt.hide"))
    if hit := [w for w in words if (p := plain(w)) and p in flat]:
        out.append(T("doubt.words", words=hit[:3]))
    if re.search("[不别勿]|匿名", name) and not hides(name, [*ways, *NO]):  # i18n: 认名字用
        out.append(T("doubt.no"))
    if CONTACT.search(flat):
        out.append(T("doubt.contact"))
    if re.search(r"[./\\。]", unicodedata.normalize("NFKC", name)):
        out.append(T("doubt.dots"))
    if re.search(r"\d{6}", flat):
        out.append(T("doubt.digits"))
    if flat in {plain(x) for x in taken}:
        out.append(T("doubt.taken"))
    return out
