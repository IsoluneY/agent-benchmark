# 声明式策略 DSL 规范

`policy.json` 是一个 UTF-8 JSON 对象，结构如下（不允许出现规范以外的多余键）：

```json
{
  "rules": [
    {"when": {"field": "risk_score", "op": "gte", "value": 80}, "decision": {"action": "reject", "gray_percent": 0}}
  ]
}
```

## 1. 顶层与规则节点

- 顶层对象键集合必须恰好为 `{"rules"}`。`rules` 必须是**非空数组**。
- 每条规则对象键集合必须恰好为 `{"when", "decision"}`。
- `decision` 对象键集合必须恰好为 `{"action", "gray_percent"}`：
  - `action`：字符串，只能是 `"allow"`、`"challenge"`、`"reject"` 之一。
  - `gray_percent`：**严格整数**（JSON number 整数，不能是布尔值 `true`/`false`，不能是浮点数如 `50.0`），取值范围 `0 <= gray_percent <= 100`。

## 2. 条件表达式 `<cond>`（可递归嵌套）

`<cond>` 只允许以下 4 种形态之一，且键集合必须严格匹配、不得含多余键：

1. 叶子比较节点：`{"field": "<字段名>", "op": "<比较符>", "value": <比较值>}`
   - `<字段名>` 只能是以下 6 个之一：`risk_score`、`amount_cents`、`vip_level`、`fail_cnt_24h`、`region`、`is_staff`。
   - `<比较符>` 只能是：`eq`、`neq`、`gt`、`gte`、`lt`、`lte`、`in`。
   - `op` 为 `in` 时，`value` 必须是数组（list），数组元素只能是 int、str 或 bool（不能是浮点数或嵌套结构）；`in` 语义为：字段值与数组中**至少一个**元素满足严格类型相等（见下）则为真。空数组的 `in` 恒为假。
   - `op` 非 `in` 时，`value` 必须是 int、str 或 bool（**严格类型**：`type(value)` 只能是 `int`、`str`、`bool` 之一，不接受 float，也不把 bool 当 int）。
2. 全部满足：`{"all": [<cond>, ...]}`，`value` 为条件数组；**空数组求值为真**。
3. 任一满足：`{"any": [<cond>, ...]}`，`value` 为条件数组；**空数组求值为假**。
4. 取反：`{"not": <cond>}`。

## 3. 严格类型相等与比较规则

- 除 `in` 外，叶子节点先检查 `type(样本字段值) is type(value)`：若类型不一致，该叶子条件**直接求值为假**（不抛异常、不做隐式转换）。
  - 特别地，Python/JSON 语义中 `bool` 与 `int` 是不同类型：`is_staff` 字段值为 `True` 时，`{"field":"is_staff","op":"eq","value":1}` 因 `type` 不同而求值为 `false`；`{"field":"is_staff","op":"eq","value":true}` 才为 `true`。
- 类型一致时：
  - `eq`：`a == b`（要求 `type(a) is type(b) and a == b`）
  - `neq`：`a != b`（在类型一致前提下）
  - `gt` / `gte` / `lt` / `lte`：对应 `>`、`>=`、`<`、`<=`（同类型数值或字符串按自然顺序比较；调用方一般只对数值字段使用大小比较）。
- `in`：对数组每个元素 `v` 判断 `type(v) is type(样本字段值) and v == 样本字段值`，任一成立即为真。

## 4. 匹配与默认返回

- 解释器**从上到下依次匹配** `rules`，第一条 `when` 求值为真的规则胜出，返回其 `decision`（原样的 `action` 与 `gray_percent`）。
- 若所有规则的 `when` 均为假（无命中），解释器返回默认决策：`{"action": "allow", "gray_percent": 0}`。因此兜底规则可写可不写。
