# 子类策略要能声明“必须有子类”

`cattrs.strategies.include_subclasses` 现在不管基类有没有子类都会配置转换器。如果基类没有子类，配置出来的 union 只有它自己，结构化时很容易把本该报错的输入悄悄放过去。我们希望调用方显式说明：这次是不是必须存在子类。

想这样改：

1. `include_subclasses(cl, converter, *, require_children: bool)` 增加一个**必填**的 `require_children` 参数，不要给默认值；
2. `require_children=True` 且基类没有任何子类（也没有显式传 `subclasses`）时，抛出 `ValueError`，消息里说明没有子类；
3. `require_children=False` 时行为和现在完全一样；
4. `subclasses`、`union_strategy`、`overrides` 的现有用法不受影响。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，源码通过 `src/` 布局导入；`src/` 下同时包含 `cattrs`、`attr`、`attrs` 与 `typing_extensions`。
