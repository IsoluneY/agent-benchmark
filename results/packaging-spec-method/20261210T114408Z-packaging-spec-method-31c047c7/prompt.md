# 把版本匹配方法改名

`packaging.specifiers` 里的匹配方法叫 `contains`，和“容器”语义混在一起。团队想把它改成 `matches`，让名字更准确。

要求：

1. `BaseSpecifier`、`Specifier`、`SpecifierSet` 上的 `contains` 方法都改名为 `matches`，参数和返回值不变；
2. 改名后这些类上**不再有** `contains` 方法——访问 `specifier.contains` 应当抛 `AttributeError`；
3. `filter()` 等现有方法的行为不变；
4. 其他行为不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
