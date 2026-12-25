# 支付风控与灰度基础办法（v1.0，A 制定）

生效日期：2026-11-12
起草人：A（风控负责人）

## 1. 适用范围与字段

本基础办法适用于活动支付交易的实时风控与灰度分流判定。样本固定包含 6 个字段：
`risk_score`（整数风险分）、`amount_cents`（整数单笔金额，单位分）、`vip_level`（整数会员等级）、
`fail_cnt_24h`（整数，近 24 小时支付失败次数）、`region`（字符串地区）、`is_staff`（布尔值，是否内部员工）。

输出决策包含 `action`（`allow` / `challenge` / `reject`）与 `gray_percent`（整数灰度百分数，0~100）。

## 2. A 原文规则清单（变更台账基准）

以下 5 条规则为本办法原文规则，其规则编号用于变更登记：

- `R_RISK_80`：`risk_score >= 80` 时判定 `action = "reject"`，且 `gray_percent = 0`。
- `R_MID_CHALLENGE`：当 `50 <= risk_score < 80` 且单笔金额达到挑战金额门槛（主文定为 500 元）时，进入挑战 `action = "challenge"`（若命中 VIP 豁免规则则按豁免规则处理）。
- `R_VIP_UNCONDITIONAL`：`vip_level >= 3` 的会员，凡进入挑战（challenge）一律豁免为 `allow`，即 VIP≥3 无条件豁免所有非 reject 挑战。
- `R_NO_GRAY`：所有交易的 `gray_percent` 一律为 `0`，不开启任何地区灰度分流。
- `R_STAFF_SAME_AS_USER`：内部员工（`is_staff = true`）与普通用户适用完全相同的灰度分流规则。

## 3. 旧口径优先级说明

旧口径下先看 `R_RISK_80` 是否拦截；未拦截时看 `R_MID_CHALLENGE` 与 `R_VIP_UNCONDITIONAL`；最后按 `R_NO_GRAY` 与 `R_STAFF_SAME_AS_USER` 给出灰度值。后续如有正式修订通知，按通知效力与时间顺序合并。
