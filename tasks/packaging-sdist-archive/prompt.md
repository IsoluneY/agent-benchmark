# 源码包文件名解析，要能声明“接不接受 zip”

`parse_sdist_filename` 现在同时接受 `.tar.gz` 和 `.zip`。但有些调用方只处理 `tar.gz`（比如解包工具链只认 tar），有些两个都要。现在没有地方声明这个意图，只能调用完再自己检查扩展名。

想这样改：

1. `parse_sdist_filename(filename, *, allow_zip: bool)` 增加一个**必填**的 `allow_zip` 参数，不要给默认值；
2. `allow_zip=True` 时行为与现在完全一样：`.tar.gz` 和 `.zip` 都接受；
3. `allow_zip=False` 时只接受 `.tar.gz`，遇到 `.zip` 抛出 `InvalidSdistFilename`，消息里说明不接受 zip；
4. 其余行为不变：返回值仍是（名字、版本）二元组，报错规则不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
