import pytest

from eavekit_sponsor import Sponsor
from eavekit_sponsor.names import closed, doubts, picked, refused

WAYS = [x.strip() for x in next(s for s in Sponsor.settings if s.key == "sponsor_hide").default.split(",")]


@pytest.mark.parametrize("note,name", [
    ("名单：小明", "小明"), ("加油！\n名单: 小 明 \n再见", "小 明"), ("昵称：「小明」", "小明"), ("名字:Ming", "Ming"), ("署名：小明", "小明"),
    ("加油", ""), ("", ""), ("小明", ""), ("名单：", ""), ("不要写名字：谢谢", ""),
])
def test_picked(note, name):
    assert picked(note) == name


@pytest.mark.parametrize("name", ["", "！！", "字" * 21, "来看 a.com", "www.x", "ｗｗｗ.x.y", "https", "小\u202e明", "小\u200b明", "小\x07明", "a" + "\u0301" * 9])
def test_refused(name):
    assert refused(name)


@pytest.mark.parametrize("name", ["小明", "is it raining？", "K*o", "屋檐听雨", "小明🎉", "José", "12345"])
def test_fine(name):
    assert doubts(name, ["官方"], set(), WAYS) == []


@pytest.mark.parametrize("name", ["匿名", "官 方", "官-方客服", "扣扣123 456", "小 明", "ＸＩＡＯ", "Dr. Who", "微信abc_12", "QQ 12345", "点我.中国", "a.de/x",
                                  "不用写我", "匿名吧", "别放我"])
def test_doubts(name):
    assert doubts(name, ["官方"], {"小明", "xiao"}, WAYS) and not refused(name)


@pytest.mark.parametrize("note,yes", [("不公开", 1), ("名单：不公开", 1), ("昵称：匿名", 1), ("名字：保密", 1), ("名字：不公开。", 1), ("署名：「不用」", 1), ("", 0),
                                      ("加油", 0), ("名单：小明", 0),
                                      ("金额不公开", 0), ("昵称：匿名\n叫我小明", 0)])
def test_closed(note, yes):
    assert closed(note, WAYS) == bool(yes)
