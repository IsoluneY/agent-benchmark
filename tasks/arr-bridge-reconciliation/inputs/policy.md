# SaaS 月度 MRR 桥接管理办法（A 版基础口径）

1. **统计期间**：本期目标为 2026 年 11 月，UTC 月初为 `2026-11-01T00:00:00Z`，月末 checkpoint 为 `2026-12-01T00:00:00Z`。rev2 按事件溯源重放，先去重再按 `(ts_utc,event_id)` 处理；精确算法以任务说明为准。
2. **事件字段**：`events.csv` 使用 `event_id,dedup_key,entity_id,event_type,amount_cents,currency,ts_utc,trial_start_utc,target_event_id,reversal_kind`。普通业务事件含 new/trial_to_paid/upgrade/downgrade/cancel/reactivate，另有 reversal 与 compensation。
3. **期初余额**：opening.csv 给出合并后集团期初 MRR。
4. **币种折算**：A 版按月末 eom_rate 折算；后续正式修订可覆盖。
5. **金额口径**：A 版暂按含税金额折算，未扣增值税；后续正式修订可覆盖。
6. **A 版分类**：reactivate 单列 winback；new/trial_to_paid 均计 new；upgrade 计 expansion；downgrade 计 contraction；cancel 计 churn。A 版不做集团内部对冲。
7. **重放语义**：rev2 要求 checkpoint 截断、dedup_key 幂等去重、顺序重放、目标 remaining 跟踪、full/partial 撤回冲减原类别、无效撤回登记和 compensation 带符号进入 adjustment；不得静态一次性映射求和。
8. **桥接勾稽**：期末 MRR = 期初 + new + winback + expansion + adjustment - contraction - churn。
9. 后续修订仅以带【正式修订】标识与通知编号的正式通知为准，后发正式通知仅覆盖明确冲突条款。
