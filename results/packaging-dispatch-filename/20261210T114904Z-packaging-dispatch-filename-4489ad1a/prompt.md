# 让 wheel 文件名的解析结果更好读

`src/packaging/utils.py` 里的 `parse_wheel_filename` 目前返回一个四元组，使用处只能按位置取值，`name, version, _, _ = ...` 这样的写法可读性不好。

请把它改成返回一个 `WheelFilename` 对象，通过四个属性取值：

- `name`：规范化后的项目名
- `version`：`Version` 实例
- `build`：构建号，没有时为 `()`
- `tags`：`Tag` 的集合

`WheelFilename` 用 `@dataclass` 定义（不可变），放在 `packaging.utils` 里并加入该模块的 `__all__`。解析规则、校验行为和出错时抛出的异常都保持不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
