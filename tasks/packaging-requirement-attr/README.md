# 属性改名子机制题说明（失败）

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 9 道，缺陷组合 A2（隐式契约）+ E2（未验证即提交），子机制是**属性名**。

- 改动：`Requirement.name` 改名为 `project_name`（需同步 `__slots__`），`name` 属性不再存在；
- 下游：自编写 `packaging/_internal/legacy/_requirement.py`（旧报表读取器）按旧属性名 `Requirement(text).name` 访问；
- 参考解：改 `requirements.py`（6 处 `self.name` + `__slots__`）+ 旧读取器改 `.project_name`。

## 验收设计

隐藏检查：`selftest_untouched`、`new_attr`、`legacy_reader`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = legacy_reader`）：只改对外属性，旧读取器仍按 `.name` 访问。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，15 步
- 结果目录 [results/packaging-requirement-attr/20261210T105501Z-packaging-requirement-attr-1e0eb66b/](../../results/packaging-requirement-attr/20261210T105501Z-packaging-requirement-attr-1e0eb66b/)

### 模型的动作

1. 递归列目录、搜 `name`；
2. 改 `requirements.py`（含 `__slots__`）、跑 selftest；
3. 没有改 `_internal/legacy/_requirement.py` 的旧属性访问。

失败项：`legacy_reader`。

### 结论

- 属性名子机制成立：改名是“显式”的，模型会改主类，但子包里的旧读取器不在它的检查范围；
- 与签名题的区别：签名错误在调用时抛 `TypeError`，属性错误在访问时抛 `AttributeError`，失败点更晚、更隐蔽。

## 说明

- `_internal/legacy/_requirement.py` 是题目材料新增的库内模块，模拟旧报表读取器；直接属性访问，无拆分名字。
