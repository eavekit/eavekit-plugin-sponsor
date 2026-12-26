"""留言留空怎么算，和照着它写的说明。换了设置，说明跟着变。"""
from .names import LONG

HIDE, ASK, NICK = "不公开", "等我点", "用爱发电昵称"


def told(blank: str, hide: list[str]) -> str:
    """放到爱发电上的那段话。"""
    say = f"在留言里写“名单：要显示的名字”，最多 {LONG} 个字"
    out = f"不想公开，写“{hide[0]}”。" if hide else ""
    if blank == NICK:
        return f"感谢名单默认用你的爱发电昵称，连同金额和日期放到赞助页。想换名字，{say}。{out}"
    if blank == ASK:
        return f"想上感谢名单，{say}，会连同金额和日期放到赞助页。没写的，我可能会用你的爱发电昵称放上去。{out}"
    return f"想上感谢名单，{say}，会连同金额和日期放到赞助页。留空就不公开。"
