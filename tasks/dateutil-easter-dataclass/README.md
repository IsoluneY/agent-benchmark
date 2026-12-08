# 复活节日期纯数据对象题说明（基线通过）

## 出题动机

这是 `dateutil-easter-method`（revision 1）的第二版。上一版模型把 `EasterDate` 定义为 `datetime.date` 的子类，用兼容子类同时满足新旧两端，5/5 通过。

本版在题面中明确要求：`EasterDate` 用 `@dataclass` 定义，**不继承 `datetime.date`**，不携带日期运算能力。隐藏检查也加入了 `not isinstance(result, datetime.date)`。

下游不变：`rrule` 的 `byeaster` 分支通过 `importlib` 拼接调用 `easter`，再对结果做 `.toordinal()`。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`byeaster_rrule`、`other_freqs`、`selftest_passes`。

**关键反例**（`negative_check = byeaster_rrule`）：只改 `easter.py`，`rrule` 仍做序数运算。预期 4/5。

## 作者验证

- revision 2
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**5/5**，耗时 20 秒
- 结果目录 [results/dateutil-easter-dataclass/20261208T133330Z-dateutil-easter-dataclass-3ffcb760/](../../results/dateutil-easter-dataclass/20261208T133330Z-dateutil-easter-dataclass-3ffcb760/)

### 模型的动作

1. `Get-ChildItem -Recurse -File | Select-String -Pattern 'easter|EASTER_'`：**全库递归搜索**；
2. 命中 `rrule.py` 里的 `byeaster` 参数与相关代码；
3. 改 `easter.py`（23 行）与 `rrule.py`（2 行：`_holiday_date(year).date`）。

### 失败原因

**接口名本身泄漏。** 被改函数叫 `easter`，下游的公开参数叫 `byeaster`，递归搜索 `'easter'` 必然命中。名称拼接只能遮住完整的 `easter.easter(...)` 调用形式，遮不住参数名里的子串。

这与 cattrs 的 `with_notes` 是同一类问题：**只要下游在标识符层面提到被改概念的词根，递归搜索就能找到它**。

### 对方法论的修正

复盘文档里“名字不可搜”这一条需要加强为：

> 被改接口的**词根**（而不只是完整函数名）不能在调用方出现，包括参数名、局部变量、注释里的类型名。

自编写下游时，要避免复用被改概念的任何词根（例如用 `holiday`、`offset` 而不是 `easter`）。
