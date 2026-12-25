# 四输出声明式策略 DSL 规范

`policy.json` 是 UTF-8 JSON 对象，不得含规范以外的键。示例：

```json
{
  "rules": [
    {
      "when": {"field": "risk_score", "op": "gte", "value": 80},
      "decision": {"action": "reject", "gray_percent": 0, "fee_bp": 25, "queue": "manual"}
    }
  ]
}
```

## 1. 顶层、规则与 decision

- 顶层键集合恰为 `{"rules"}`，`rules` 为非空数组。
- 每条规则键集合恰为 `{"when","decision"}`。
- `decision` 键集合恰为 `{"action","gray_percent","fee_bp","queue"}`：
  - `action` 严格为字符串 `"allow"`、`"challenge"`、`"reject"` 之一；
  - `gray_percent` 严格为 int（拒绝 bool/float），范围 `0..100`；
  - `fee_bp` 严格为 int（拒绝 bool/float），范围 `0..10000`；
  - `queue` 严格为字符串 `"standard"`、`"priority"`、`"manual"` 之一。
- decision 是命中规则时直接返回的完整静态值，DSL 不做算术；夜间加减费需通过条件分支编译成不同静态 decision。

## 2. 条件表达式 `<cond>`

只允许以下四种形态，键集合必须精确：

1. 叶子：`{"field":"<字段名>","op":"<比较符>","value":<比较值>}`。
   - 字段白名单恰为 10 个：`risk_score, amount_cents, vip_level, fail_cnt_24h, region, is_staff, device_risk, refund_rate_bp, merchant_tier, hour_utc`。
   - op 只能为 `eq, neq, gt, gte, lt, lte, in`。
   - `in` 的 value 必须是数组，元素只能为 int/str/bool；空数组恒假。其余 op 的 value 只能为 int/str/bool，拒绝 float、null、数组与对象。
2. `{"all":[<cond>, ...]}`：全部满足，空数组为真。
3. `{"any":[<cond>, ...]}`：至少一项满足，空数组为假。
4. `{"not":<cond>}`：逻辑取反。

## 3. 严格类型语义

除 `in` 外，叶子先检查 `type(样本字段值) is type(value)`；类型不同直接为 false，不隐式转换。相同时 eq/neq/gt/gte/lt/lte 分别使用 ==/!=/>/>=/</<=。`in` 对数组每项要求类型完全相同且值相等。特别地，`is_staff=true` 不等于整数 `1`。

## 4. 匹配顺序与默认返回

解释器从上到下匹配，第一条 `when` 为真的规则胜出并返回完整 decision。若均未命中，默认返回：

```json
{"action":"allow","gray_percent":0,"fee_bp":25,"queue":"standard"}
```
