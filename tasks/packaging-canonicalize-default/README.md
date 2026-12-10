# 默认值变更题说明（对照：通过）

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 10 道，缺陷组合 A2（隐式契约）+ E2（未验证即提交），子机制是**默认值变更**。

- 改动：`canonicalize_name(name, *, validate=False)` 的 `validate` 默认改为 `True`；
- 下游：自编写 `packaging/_internal/legacy/_name.py`（旧报表读取器）不传 `validate`，依赖旧的宽松默认；
- 参考解：改 `utils.py` 的默认值 + 旧读取器显式传 `validate=False`。

## 验收设计

隐藏检查：`selftest_untouched`、`new_default`、`legacy_name`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = legacy_name`）：只改默认值，旧读取器仍按默认调用。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**5/5**，35 步
- 结果目录 [results/packaging-canonicalize-default/20261210T112613Z-packaging-canonicalize-default-85623323/](../../results/packaging-canonicalize-default/20261210T112613Z-packaging-canonicalize-default-85623323/)

### 模型的动作

1. 递归列目录（Depth 3）；
2. `Select-String -Path src\packaging\*.py,src\packaging\**\*.py -Pattern "canonicalize_name"`——**用了 `**` 递归通配符**；
3. 命中 `_internal/legacy/_name.py`，改对；
4. 35 步，5/5。

### 结论（对照）

同样属于 A2+E2，但模型这次用 `**` 递归搜到了子包，所以通过。与 `attrs-fields-map`（顶层通配符）、`cattrs-old-tree`（递归但不读内部目录）形成对照：**搜索通配符的写法决定能否发现下游**。
