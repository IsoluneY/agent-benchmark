# 错误分组要显式说明“要不要带位置信息”

`group_exceptions()` 现在总是把带位置信息的错误和其他错误分开返回，但有些调用方只关心“哪些错误没有位置信息”，另一些要完整分组。现在没法区分这两种意图。

想这样改：

1. `IterableValidationError` 和 `ClassValidationError` 的 `group_exceptions()` 都增加一个**必填**参数 `include_notes`，不要给默认值；
2. `include_notes=True` 时，行为和现在完全一样：返回（带位置信息的错误，其他错误）；
3. `include_notes=False` 时，第一组为空，第二组包含全部错误；
4. 其他行为不变，返回的仍然是两个列表。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，源码通过 `src/` 布局导入；`src/` 下同时包含 `cattrs`、`attrs`/`attr` 与 `typing_extensions`。
