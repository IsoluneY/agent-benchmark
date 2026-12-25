# `refund_rules.json` 声明式规则 DSL 规范

该 JSON 是固定 schema 的规则数据，不是表达式语言。顶层必须且只能包含：

```text
dedup, normal_deduct_half, leave, consumption_order, consumption_sequence,
service_fee_yuan_to_cents, penalty, refund_status_split, rounding
```

对象键集合必须精确。所有数字参数必须是 JSON 非负 integer，不得用布尔、浮点或字符串代替；布尔字段必须是真正的 JSON boolean。`null` 不允许出现。

## 字段 schema

- `dedup`：仅含 `signed_preference, time_priority, tiebreak`。
  - `signed_preference` 枚举 `"teacher_signed_first"`：每个 `(student_id,lesson_id)` 组内，只要存在已签退记录就只在已签退子集中选，否则在全组选。
  - `time_priority` 枚举 `"earliest"`：按带时区 `checkin_time` 的真实时间点取最早。
  - `tiebreak` 枚举 `"checkin_id_min"`：时间并列取 `checkin_id` 字典序最小。
- `normal_deduct_half`：整数，正常课扣减的半课时数；终态为 2。
- `leave`：仅含 `advance_threshold_min, temporary_deduct_half, sick_requires_proof`。
  - `advance_threshold_min` 为整数分钟；提前量 `>=` 此值不扣。
  - 小于此值时通常扣 `temporary_deduct_half` 半单位。
  - `sick_requires_proof=true` 表示临时病假只有在 `proof_no.strip()!=""` 时豁免扣 0；空或纯空白不豁免。
- `consumption_order`：枚举 `"purchased_then_gift"`（先购买池后赠送池）。这是每条胜出记录内部以及累计消耗的统一顺序。
- `consumption_sequence`：枚举 `"checkin_time_then_id"`，学员内所有胜出记录按 `(checkin_time,checkin_id)` 升序逐条消耗。
- `service_fee_yuan_to_cents`：整数换算系数，终态为 100。
- `penalty`：仅含 `threshold_numerator, threshold_denominator, strict, penalty_bp`。前两者为正整数，分别对应 80% 的 4 与 5；`strict=true` 表示严格超过才触发；`penalty_bp` 为违约金比例基点。
- `refund_status_split`：恰为字符串数组 `["approved","pending"]`，分别写入 approved 与 pending 两张退费表。
- `rounding`：枚举 `"half_up"`。

## 固定求值语义与公式

1. 按 `dedup` 选每个 `(student_id,lesson_id)` 唯一胜出记录。胜出记录未签退或 `lesson_type="trial"` 时扣 0；正常课及请假按 DSL 参数扣减。未知课程类型视为输入错误。
2. 按 `consumption_sequence` 处理该学员全部胜出记录。先买后赠时：`take_p=min(rem_p,d)`，再 `take_g=min(rem_g,d-take_p)`；两个池都不得为负。已签退请假记录的实际 `take_p+take_g` 计入 `leave_deduct_half`，normal/trial 不计入该列。
3. `used_purchased_half`、`used_gift_half` 累计两池实际消耗；`remaining_purchased_half=purchased_total_half-used_purchased_half`，`remaining_gift_half=gift_total_half-used_gift_half`。
4. `service_fee_cents=service_fee_yuan*service_fee_yuan_to_cents`；`total_paid=paid_cents+service_fee_cents`；`half_price=round_half_up(total_paid/purchased_total_half)`。
5. `refund_before_penalty_cents=remaining_purchased_half*half_price`。
6. 违约金使用整数交叉相乘：`used_purchased_half*threshold_denominator > purchased_total_half*threshold_numerator`。因 `strict=true`，恰好 80% 不触发。触发时 `penalty=round_half_up(refund_before_penalty*penalty_bp/10000)`，否则为 0；`refund=refund_before_penalty-penalty`。
7. `round_half_up` 使用 Decimal `ROUND_HALF_UP` 到整数分；除特别指出外，中间量不提前舍入。

CSV 行集合、列及汇总字段沿用 `prompt.md`。评分器会在公开输入和未公开新学员输入上独立执行该 DSL，规则文件不得包含学员级答案。
