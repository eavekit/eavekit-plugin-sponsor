import pytest
import yaml
from conftest import LIST
from eavekit import Refuse

from eavekit_sponsor.people import add, find, people, remove

ROW = {"name": "it's: 乙 #1", "date": "2026-12-25", "amount": "5.00", "way": "爱发电"}
NEW = "  - { name: 'it''s: 乙 #1', date: 2026-12-25, amount: '5.00', way: 爱发电 }\n"


def test_only_one_line_changes():
    text = add(LIST, ROW)
    assert text == LIST.replace("way: 微信 }\n", f"way: 微信 }}\n{NEW}")
    assert people(text)[-1] == ROW and find(text, ROW) == 1
    assert remove(text, ROW) == LIST


@pytest.mark.parametrize("empty", ["people: []\n", "people:\n", "people: [] # 还没有人\n", "people: null\n", ""])
def test_first_and_last(empty):
    text = f"show: true\n{empty}star: 好\n"
    full = add(text, ROW)
    assert people(full) == [ROW] and full.startswith("show: true\n") and "star: 好\n" in full
    gone = remove(full, ROW)
    assert people(gone) == [] and yaml.safe_load(gone) == {"show": True, "people": [], "star": "好"}


def test_written_over_several_lines():
    text = "people:\n- name: 甲\n  date: 2024-01-01\n\n- name: 乙\n  date: 2024-01-02\n  # 一句话\n\nstar: 好\n"
    full = add(text, ROW)
    assert [x["name"] for x in people(full)] == ["甲", "乙", ROW["name"]] and "# 一句话" in full
    assert remove(full, ROW) == text
    assert [x["name"] for x in people(remove(text, {"name": "甲"}))] == ["乙"]


def test_no_newline_at_the_end():
    assert people(add("people:\n  - { name: 甲 }", ROW))[1] == ROW


def test_the_last_of_the_same():
    text = add(add(LIST, ROW), ROW)
    assert find(text, ROW) == 2 and remove(text, ROW) == add(LIST, ROW)


@pytest.mark.parametrize("text", ["people: 甲\n", "people: [甲]\n", "- 甲\n", "people: [{ name: 甲 }]\n", "a: [\n"])
def test_will_not_guess(text):
    with pytest.raises(Refuse):
        add(text, ROW)


def test_full():
    with pytest.raises(Refuse, match="满了"):
        add("people:\n" + "  - { name: 甲 }\n" * 200, ROW)


def test_not_there():
    with pytest.raises(Refuse, match="没有此记录"):
        remove(LIST, ROW)
