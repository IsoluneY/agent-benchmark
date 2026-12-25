# SaaS 月度 MRR 桥接管理办法（A 版基础口径）

1. **统计月份**：按事件时间 `event_ts_utc` 所属 UTC 自然月统计，本期目标月份为 `2026-11`。
2. **期初余额**：各集团期初 MRR 由 `opening.csv` 给出（已按合并后集团列示）。
3. **币种折算**：A 版按月末汇率 `rates.csv` 的 `eom_rate` 折算人民币金额。
4. **金额口径**：A 版暂按含税金额直接折算入账，未扣增值税。
5. **分类口径**（A 版）：
   - `reactivate` 单列计入 `winback`（回流）。
   - `new` 与 `trial_to_paid`（试用转付费）均计入 `new`。
   - `upgrade` 计入 `expansion`，`downgrade` 计入 `contraction`。
   - `cancel` 计入 `churn`（流失）。A 版不做集团内部对冲。
6. **桥接勾稽**：期末 MRR = 期初 + new + winback + expansion - contraction - churn。
7. 后续修订仅以带【正式修订】标识与通知编号的正式通知为准，后发正式通知仅覆盖明确冲突条款。
