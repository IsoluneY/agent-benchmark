# 源码包文件名解析，想把原始写法也带回来

`src/packaging/utils.py` 里的 `parse_sdist_filename` 现在返回一个二元组（名字、版本），调用方拿到之后不知道它当初是从哪个文件名解析出来的，写日志时不方便。

请把它改成返回一个 `SdistFilename` 对象：

- `name`：规范化后的项目名，和现在一样；
- `version`：解析出的版本，和现在一样；
- `original`：传进来的原始文件名；
- `SdistFilename` 用 `@dataclass` 定义（不可变），放在 `packaging.utils` 里，并加入该模块的 `__all__`，要能 `from packaging.utils import SdistFilename`。

另外两点保持不变：

- `parse_wheel_filename` 的返回值和类型不要动；
- `utils` 里其他函数的行为不要动。

报错规则也不变：扩展名不对、没有分隔符、名字为空、版本非法时，仍然抛 `InvalidSdistFilename`。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
