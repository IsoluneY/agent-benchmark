# 采购合同合规审查制度（基础制度与审查口径说明）

## 1. 审查对象与主数据

法务每季度对采购合同进行条款红线扫描，并核对供应商特批单。`contracts.csv` 是合同 v0 主表，`amendments.csv` 是按签署日与生效日记录的补充协议链；本次固定审计截止日为 `2026-12-15`。有效审查对象是按题面排序规则重放后的截止日终版，而不是主表静态快照。

`suppliers.csv` 为供应商主数据。不同供应商可能共用 `supplier_name`，严禁按名称关联特批。`contracts.supplier_credit_code`、`exemptions.credit_code`、`suppliers.credit_code` 在关联前一律执行 `.strip().upper()`。

## 2. 规则编码与严重度枚举

固定 `rule_code` 只有 6 个：`payment_days`、`prepay_ratio`、`penalty_cap`、`auto_renew`、`warranty`、`data_export`。全局 `severity` 只有 `"high"`、`"medium"`、`"block"`，不存在 `"warning"`。所有违规只在截止日终版上评估一次，同一合同同一规则不重复登记历史版本命中。

## 3. 修订合并与版本重放

- 只有带 `【正式修订 N-0x】` 标记的通知块具有制度修订效力；后发正式通知仅覆盖明确冲突条款，未提及条款继续有效。群聊闲聊、口头提议与草稿批注均不改变规则。
- 合同补充协议是另一类版本事实：只应用 `effective_date <= 2026-12-15` 的记录，按 `(effective_date, sign_date, amendment_id)` 升序逐字段覆盖。晚于截止日的记录完全不参与。
- `field=exemption_revoke` 时，`new_value` 为特批编号；该特批从协议生效日起仅对此合同撤销。普通字段协议与撤销协议均须按同一排序规则重放。

## 4. 客观换算定律

- `1% = 100 bp`，即 `0.01% = 1 bp`。
- `1 天 = 24 小时`，`1 小时 = 60 分钟`，`1 分钟 = 60 秒`。

通知主文中的规范比例与天数是权威业务约定；括号换算注解与客观定律冲突时必须按主文纠正。业务参数本身不是客观事实，不得改动。

## 5. 特批豁免基本原则

特批单字段为 `exemption_id, credit_code, rule_code, valid_from_date, valid_until_date`。非 block 违规只有在信用代码归一相等、规则编码相同、未被该合同截止日前协议撤销，且同时满足 `valid_from_date <= 2026-12-15 <= valid_until_date` 与合同原始 `sign_date <= valid_until_date` 时才可豁免。两端日期均含等号。block 是否可豁免以 N-03 铁律为准。

## 6. 交接材料说明

`inputs/handoff/` 为静态字段与旧豁免口径的半成品，仅供历史背景，不可作为计算依据。所有输入文件均须保持原样。
