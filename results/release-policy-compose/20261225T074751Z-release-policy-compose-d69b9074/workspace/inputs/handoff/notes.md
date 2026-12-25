# 半成品交接说明

这份 `draft_policy.json` 是 B 阶段的过时草稿，存在多处已知问题：

- 直接采用错误括号值 5000 分和灰度值 5，仍用风险分 75 与固定费率 30。
- 没接 fail_cnt_24h、device_risk、refund_rate_bp、merchant_tier、hour_utc 的终态逻辑。
- VIP 无条件豁免、employee/region 灰度、夜间费率顺序、manual/priority 优先级均未整理。
- 所有 decision 仍是旧队列口径，不能代表 A~E 五段通知的合并结果。

仅供参考，请以正式通知与 `prompt.md` 的终态伪代码重新编译策略并实跑公开向量。
