# 让名称规范化默认就做校验

`packaging.utils.canonicalize_name` 现在默认**不校验**名称合法性（`validate=False`），非法名称会被原样返回。团队希望默认就校验，非法名称直接报错，把“宽松”变成需要显式选择的行为。

要求：

1. `canonicalize_name` 的 `validate` 参数默认值从 `False` 改为 `True`；
2. 默认调用遇到非法名称时抛 `packaging.utils.InvalidName`；显式 `validate=False` 时保持旧行为（不校验，原样规范化）；
3. 合法名称的规范化结果不变；
4. 其他行为不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
