# 参数类型是怎么定下来的，想看清楚

我们在写一批命令行工具，参数类型很多是运行时拼出来的（有时传 `int`，有时传 `click.Path()`，有时干脆不传、让它看默认值）。现在 `convert_type` 只告诉我们最后用的是哪个类型，看不出它是怎么定下来的，排查“为什么这个参数变成了字符串”很费劲。

想这样改：

1. `convert_type` 返回一个叫 `ResolvedType` 的结果对象（放在 `click.types` 里），里面有两个东西：`param_type`（现在返回的那个类型对象）和 `origin`（这个类型是怎么定下来的）；
2. `origin` 用几个固定的说法：直接传类型对象是 `str` / `int` / `float` / `bool`，传一个已经建好的参数类型是 `param_type`，传元组是 `tuple`，什么都没传但给了默认值是 `inferred`，什么都没传也没有默认值是 `default`，其他情况是 `callable`；
3. 再加一个 `types.describe(ty)`，返回一句给人看的描述，包含类型名的大写形式和来源，比如整数是 `INTEGER: int`；
4. 现有的行为不要变：`click.Option(type=int)` 还是整数，`click.Tuple([int, str])` 还是能正常拆，`click.prompt(type=int)` 也还是能读整数。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
