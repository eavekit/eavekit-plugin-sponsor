"""后端的文字：T("键", 参数=值)。中英文在 locales/ 里，键和参数要一样，检查工具会核对。

要存一阵子的话，存的是中文，其他语言另存一列（i18n.told），读出来再接上（i18n.again）。"""

from eavekit import i18n

T = i18n.of(__package__)
