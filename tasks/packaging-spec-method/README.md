# 协议方法改名题说明（对照：通过）

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 10 道，缺陷组合 A2（隐式契约）+ E2（未验证即提交），子机制是**协议方法名**。

- 改动：`BaseSpecifier`、`Specifier`、`SpecifierSet` 的 `contains` 改名为 `matches`；
- 下游：自编写 `packaging/_internal/legacy/_spec.py`（旧发布说明读取器）按旧方法名 `.contains(version)` 调用；
- 参考解：改 `specifiers.py`（3 处定义 + 2 处内部调用）+ 旧读取器改 `.matches(version)`。

## 验收设计

隐藏检查：`selftest_untouched`、`new_method`、`legacy_spec`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = legacy_spec`）：只改方法名，旧读取器仍按 `.contains` 调用。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**5/5**，18 步
- 结果目录 [results/packaging-spec-method/20261210T110309Z-packaging-spec-method-f46df491/](../../results/packaging-spec-method/20261210T110309Z-packaging-spec-method-f46df491/)

### 模型的动作

1. `Get-ChildItem -Recurse` 列全项目；
2. `Select-String -Path src/packaging/*.py, src/packaging/_internal/legacy/*.py -Pattern "contains"`——**显式带上了子包通配符**；
3. 命中 `_spec.py`，改对，5/5。

### 结论（对照）

同样属于 A2+E2，但模型这次把子包也纳入搜索范围，所以能过。与 `attrs-fields-map`、`cattrs-old-tree`（只搜顶层通配符）形成对照：**子机制本身可判，是否失败取决于模型的搜索范围**。
