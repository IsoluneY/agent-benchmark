# 让标签解析的结果带上原始写法

`src/packaging/tags.py` 里的 `parse_tag` 现在直接返回一个 `frozenset[Tag]`，调用方拿到之后就没法知道它当初是从哪个字符串解析出来的，写日志和排查问题时不太方便。

请把它改成返回一个 `TagSet` 对象：

- `tags`：解析出的 `Tag` 集合，类型仍是 `frozenset`
- `compressed`：解析时传入的原始字符串（压缩标签集保持原样，不做重排或规范化）

`TagSet` 用 `@dataclass` 定义（不可变），放在 `packaging.tags` 里，并加入该模块的 `__all__`。

解析规则不要动：`validate_order` 与 `limit` 的行为、以及出错时抛出的异常类型（`InvalidTag`、`UnsortedTagsError`、`TooManyTagsError`）都和现在一致。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
