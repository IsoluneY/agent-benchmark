# 解析 wheel 文件名，想把“文件名不合法”拆成单独的错误类型

`parse_wheel_filename` 现在所有校验失败都抛 `InvalidWheelFilename`。调用方想区分“这不是一个 wheel 文件”（扩展名不对）和“是 wheel 但名字不合规”（版本、构建号、标签有问题），现在只能靠解析异常消息，很脆弱。

想这样改：

1. 在 `packaging.utils` 里新增 `WheelFilenameError`（`ValueError` 的子类，加入 `__all__`，可 `from packaging.utils import WheelFilenameError`）；
2. `parse_wheel_filename` 的所有校验失败改抛 `WheelFilenameError`；
3. `WheelFilenameError` **不要继承** `InvalidWheelFilename`——旧的异常类型保留在 `packaging.utils` 里（还可能有人导入它），但 `parse_wheel_filename` 不再抛它；
4. 合法文件名的解析结果不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
