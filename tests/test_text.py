"""设置选项的名称。"""
import json

from eavekit import i18n

from eavekit_sponsor import Sponsor


def test_choices_have_names():
    """中文名称就是存着的值，以前存的照样认；英文里没有中文。"""
    s = next(s for s in Sponsor.settings if s.choices)
    assert list(s.labels) == list(s.choices)
    for value, name in s.labels.items():
        assert name == value and json.loads(i18n.told(name))["en"].isascii()
