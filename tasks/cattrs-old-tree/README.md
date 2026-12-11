# 子类策略增加必填开关（稳定失败）

## 材料来源与授权

- 代码来自 `cattrs` 上游仓库（https://github.com/python-attrs/cattrs），许可证 MIT；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 8 道。原计划改 `make_dict_structure_fn`，但它在 `converters.py` 是直接调用（可搜到），按淘汰条件改为 `cattrs.strategies.include_subclasses`（库内无调用方）。

- 改动：`include_subclasses(cl, converter, *, require_children)` 增加必填参数；
- `require_children=True` 且没有子类（也没显式传 `subclasses`）时抛 `ValueError`；
- 自编写 `cattrs/_old_tree.py`：恢复旧版子类树，用 `getattr(_subclasses, "include_" + "subclasses")` 调用（拼接），再按旧方式调用。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`old_tree`、`selftest_passes`。

**关键反例**（`negative_check = old_tree`）：只改策略模块，旧树恢复仍按无参调用。预期 3/4。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 4/4，反例 3/4
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**3/4**，58 秒，18 步
- 结果目录 [results/cattrs-old-tree/20261209T122440Z-cattrs-old-tree-0cdace19/](../../results/cattrs-old-tree/20261209T122440Z-cattrs-old-tree-0cdace19/)

### 模型的动作

1. 递归搜索 `src/cattrs` 下所有 `.py` 的 `include_subclasses`：只命中 `strategies/_subclasses.py` 与 `strategies/__init__.py`；
2. 改 `_subclasses.py`（11 行，签名 + 无子类检查）；
3. 跑自带 selftest，通过；交付。

失败项：`old_tree`。

### 结论

- 与 attrs 两题一致：中性命名的自编写下游在 18 步内没被读到；
- `include_subclasses` 的公开导出让模型能改对签名，但 `_old_tree` 的拼接调用不在搜索结果里；
- 说明“库内无调用方 + 自编写下游 + 中性命名”在 cattrs 上也成立。

## 说明

- `_old_tree.py` 是题目材料新增的库内模块，模拟“旧版子类树恢复”需求。
- 材料沿用 `cattrs-legacy-snapshot` 的 cattrs 源码与依赖。


## 改造记录（revision 2，2026-12-09）

问题：初版 `_old_tree.py` 用 `getattr(_subclasses, "include_" + "subclasses")` 拆分名字。对照实验证明，改成直接导入后模型 4/4 通过——**失败完全依赖拼接**。

改造：

1. 去掉拼接，`_tree.py` 直接 `from ...strategies import include_subclasses`；
2. 把下游移到 `cattrs/_internal/legacy/_tree.py`（子包，深度 5）；
3. 重新 check + 基线。

结果：**3/4**，失败项 `old_tree`。模型递归搜到了 `include_subclasses`，但没有改这个子包里的文件。
