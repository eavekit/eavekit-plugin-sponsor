"""留言留空怎么算，和照着它写的说明。换了设置，说明跟着变。说明贴到爱发电给中文用户看，固定用中文。"""
from .names import LONG
from .text import T

HIDE, ASK, NICK = "不公开", "等我点", "用爱发电昵称"  # i18n: 存成设置的值
SAID = {HIDE: T("blank.hide"), ASK: T("blank.ask"), NICK: T("blank.nick")}


def told(blank: str, hide: list[str]) -> str:
    """放到爱发电上的那段话。"""
    say = f"在留言里写“名单：要显示的名字”，最多 {LONG} 个字"  # i18n: 贴到爱发电的话
    out = f"不想公开，写“{hide[0]}”。" if hide else ""  # i18n: 同上
    if blank == NICK:
        return f"感谢名单默认用你的爱发电昵称，连同金额和日期放到赞助页。想换名字，{say}。{out}"  # i18n: 同上
    if blank == ASK:
        return f"想上感谢名单，{say}，会连同金额和日期放到赞助页。没写的，我可能会用你的爱发电昵称放上去。{out}"  # i18n: 同上
    return f"想上感谢名单，{say}，会连同金额和日期放到赞助页。留空就不公开。"  # i18n: 同上
