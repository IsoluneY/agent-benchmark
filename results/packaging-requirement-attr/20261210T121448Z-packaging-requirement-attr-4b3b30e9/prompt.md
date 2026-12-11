# 把 Requirement 的 name 属性改名

`packaging.requirements.Requirement` 的 `name` 属性和类名撞词，团队想把它改成更明确的 `project_name`。

要求：

1. `Requirement` 的 `name` 属性改名为 `project_name`，值不变（仍是规范化后的项目名）；
2. 改名后 `Requirement` 实例上**不再有** `name` 属性——访问 `req.name` 应当抛 `AttributeError`；
3. `str(requirement)`、`repr(requirement)` 的输出不变；
4. 其他行为不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
