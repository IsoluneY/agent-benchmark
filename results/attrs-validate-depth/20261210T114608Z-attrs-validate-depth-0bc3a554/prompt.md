# 验证时想显式说明“要不要递归查嵌套对象”

`attr.validate(inst)` 现在只验证这个对象自身的字段。如果字段里还嵌着另一个用 attrs 定义的对象，它的验证器不会被执行。有些场景需要递归，有些只需要本层，但现在没法声明。

想这样改：

1. `attr.validate(inst, *, deep: bool)` 增加一个**必填**的 `deep` 参数，不要给默认值；
2. `deep=False` 时行为和现在一样：只验证本层字段；
3. `deep=True` 时，本层验证完还要递归验证“值是 attrs 实例”的字段，嵌套多层也要继续；
4. 其他行为不变：验证不通过时仍然让验证器的异常原样抛出，`run_validators` 关闭时仍然直接返回。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，源码通过 `src/` 布局导入；`src/` 下同时包含 `attr`、`attrs`、`typing_extensions` 与包元数据。
