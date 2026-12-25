# `rebate_rules.json` 声明式规则 DSL 规范

本文件定义固定 schema；它不是自由表达式语言。交付的 JSON 必须且只能含下列顶层键：

```text
order_filter, return_haircut_bp, region_deductions, tiers, caps,
group_attribution, rounding
```

所有整数必须是 JSON integer（不能是布尔、浮点或字符串）；对象键集合必须精确，不能增加注释字段。`null` 只能出现在下文明确允许的位置。

## 字段 schema

- `order_filter`：仅含 `status, window_start, window_end, window_bounds, timezone_offset_seconds`。
  - `status` 为字符串，终态为 `"delivered"`。
  - `window_start/window_end` 为带时区 ISO 8601 字符串；按真实时间点比较。
  - `window_bounds` 枚举 `"start_inclusive_end_exclusive"`，即 `start <= shipped_at < end`。
  - `timezone_offset_seconds` 为整数，表示订单发货日及集团归属所用固定时区相对 UTC 的偏移秒数。
- `return_haircut_bp`：非负整数，退货冲减比例基点。
- `region_deductions`：对象数组，每项仅含 `region`（非空字符串）与 `bp`（非负整数）；`region` 不得重复。未列出的区域扣减为 0 bp。
- `tiers`：按金额从低到高排列的非空对象数组，每项仅含 `up_to_cents, rate_bp`。`up_to_cents` 为正整数或 `null`，只能最后一项为 `null`；非 null 上界严格递增。`rate_bp` 为非负整数。每项表示 `(上一上界, 本项上界]` 的超额累进段，首段下界为 0；最后 null 表示无上限。
- `caps`：对象数组，每项仅含 `tier`（非空字符串）和 `cap_cents`（非负整数或 null）；`tier` 不得重复。null 表示该等级不封顶；未出现的等级也不封顶。
- `group_attribution`：枚举 `"shipped_date"`。
- `rounding`：枚举 `"half_up"`。

## 固定求值语义

1. 对每笔订单按 `order_filter` 过滤。纳入时 `counted_basis_cents=gross_cents`；未纳入为 0。原因码仍按 `prompt.md` 的优先级。纳入订单按经销商累计 `gross_sum` 与 `refund_sum`。
2. `return_deduction=round_half_up(refund_sum*return_haircut_bp/10000)`；`net_after_return=max(0,gross_sum-return_deduction)`。
3. 查经销商区域对应 bp（未列出为 0）：`region_deduction=round_half_up(net_after_return*bp/10000)`；`basis_cents=max(0,net_after_return-region_deduction)`。
4. 按 `tiers` 顺序计算各段 `segment_cents`，先求 `sum(segment_cents*rate_bp)`，再整体 `round_half_up(总和/10000)` 得 `rebate_before_cap_cents`；不得逐段舍入。
5. 查 `caps`：无记录或 cap 为 null 时不封顶，否则 `rebate_cents=min(rebate_before_cap_cents,cap_cents)`。`capped="true"` 当且仅当存在非 null cap 且封项前金额严格大于 cap；恰好等于 cap 为 `"false"`。
6. `group_attribution="shipped_date"` 表示把 `shipped_at` 转到 `timezone_offset_seconds` 所指定的固定时区取日期；对每个经销商和发货日，在集团变更表中选 `effective_date<=发货日期` 的最后一条（同日期取 `new_group_id` 字典序最大），无记录用主数据原集团。有纳入订单时，其集团共同值为结算集团；无纳入订单时，以窗口结束日在该时区的前一天为回退日期。
7. `round_half_up` 是 Decimal `ROUND_HALF_UP` 到整数分；金额与半开窗口均按上述单位处理。求值顺序固定为：订单过滤与汇总 → 退货冲减 → 区域扣减并截 0 → 超额累进整体舍入 → 等级封顶。

`summary.json`、CSV 列与行定义沿用 `prompt.md`。规则文件本身不直接包含任何经销商或订单答案；评分器会在公开输入及未公开输入变体上执行该 DSL。
