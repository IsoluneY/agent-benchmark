# 把 wheel 文件名解析收进内部模块

`packaging.utils` 现在同时放着 `parse_wheel_filename` 和 `parse_sdist_filename`。我们想把 wheel 这一块的实现收进内部模块，`utils` 只保留对外常用的名字。

要求：

1. 把 `parse_wheel_filename`（含它的辅助正则与类型别名使用）移到新模块 `packaging._internal.wheels`，函数名、参数、返回值、报错行为都不变；
2. `packaging.utils` **不再导出** `parse_wheel_filename`——`from packaging.utils import parse_wheel_filename` 应当抛 `ImportError`，`__all__` 里也不要再出现它；
3. 项目现有功能保持不变；
4. 新模块要能 `from packaging._internal.wheels import parse_wheel_filename`。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
