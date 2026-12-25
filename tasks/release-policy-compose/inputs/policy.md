# 支付风控与灰度基础办法（v1.0，A 制定）

生效日期：2026-11-12
起草人：A（风控负责人）

## 1. 适用范围与字段

本基础办法适用于活动支付交易的实时风控、灰度、费率与队列判定。样本固定包含 10 个字段：`risk_score`（int）、`amount_cents`（int，分）、`vip_level`（int）、`fail_cnt_24h`（int）、`region`（str）、`is_staff`（bool）、`device_risk`（`low`/`medium`/`high`）、`refund_rate_bp`（int）、`merchant_tier`（int，1/2/3）、`hour_utc`（int，0..23）。

输出决策包含 `action`（allow/challenge/reject）、`gray_percent`（int，0..100）、`fee_bp`（int，0..10000）与 `queue`（standard/priority/manual）。

## 2. A 原文规则清单（变更台账基准）

以下 8 条规则为本办法原文规则，编号用于变更登记：

- `R_RISK_80`：`risk_score >= 80` 时 `action="reject"` 且 `gray_percent=0`。
- `R_MID_CHALLENGE`：`50 <= risk_score < 80` 且单笔金额达到挑战门槛（主文 500 元）时进入 `challenge`；VIP 豁免另算。
- `R_VIP_UNCONDITIONAL`：`vip_level >= 3` 的会员，凡进入非 reject 挑战一律豁免为 `allow`，不设金额上限。
- `R_NO_GRAY`：所有交易的 `gray_percent` 一律为 `0`，不开启任何地区或夜间灰度。
- `R_STAFF_SAME_AS_USER`：内部员工与普通用户适用完全相同的灰度规则。
- `R_FEE_FLAT_30`：所有非 reject 交易的 `fee_bp` 固定为 `30`，不区分夜间或商户等级。
- `R_QUEUE_ALL_STANDARD`：所有交易的 `queue` 固定为 `"standard"`。
- `R_DEVICE_IGNORE`：设备风险字段 `device_risk` 不参与拦截判定，即使为 `high` 也不因此 reject。

## 3. 旧口径优先级说明

旧口径先看 `R_RISK_80`；未拦截时看 `R_MID_CHALLENGE` 与 `R_VIP_UNCONDITIONAL`；随后应用灰度、固定非 reject 费率 30、全量 standard 队列，并忽略设备风险。后续正式通知按时间顺序做部分覆盖，未提及条款保留。
