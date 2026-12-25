# 采购合同合规审查制度（基础制度与审查口径说明）

## 1. 审查对象与主数据
- 法务每季度对采购合同进行条款红线扫描，并核对供应商特批单（豁免函）有效性。
- `contracts.csv` 为待审合同清单，每行一份合同；`suppliers.csv` 为供应商主数据（供应商名称与统一社会信用代码 `credit_code`）。
- 不同供应商可能使用相同的 `supplier_name`（如集团同名或重名主体），**严禁按供应商名称关联特批或判断豁免**，只能按信用代码关联。
- 信用代码归一化规则：对 `contracts.supplier_credit_code`、`exemptions.credit_code` 以及 `suppliers.credit_code` 一律先做 `.strip().upper()`（去首尾空白并转大写）再比较。部分合同和特批单中的信用代码带有首尾空格、制表符或小写字母。

## 2. 规则编码与严重度枚举
固定 `rule_code` 只有 6 个：
- `payment_days`：账期天数（对应 `payment_days` 字段）。
- `prepay_ratio`：预付款比例（对应基点字段 `prepay_bp`）。
- `penalty_cap`：违约金上限比例（对应基点字段 `penalty_cap_bp`）。
- `auto_renew`：自动续约提前通知小时数（对应 `auto_renew` 与 `renew_notice_hours`；非自动续约合同 `renew_notice_hours` 填 `"0"`，且不触发自动续约规则）。
- `warranty`：质保期月数（对应 `warranty_months`）。
- `data_export`：数据跨境传输安全评估备案（对应 `data_cross_border` 与 `scc_filing_no`）。

全局 `severity` 枚举只有三种字符串：`"high"`、`"medium"`、`"block"`。**不存在 `"warning"` 这一最终严重度取值。**

## 3. 修订合并与效力规则
- 本制度为 A 版初始口径；后续正式修订通知（见 `im-log.md`）可对条款做部分覆盖。
- 只有带 `【正式修订 N-0x】` 标记的通知块具有修订效力；按发送时间先后，后发正式通知仅覆盖与其明确冲突的条款，未提及的先前条款继续有效。
- 群聊闲聊、口头提议、投票接龙、未标正式的草稿批注或 `【修订建议】` 等均不改变规则。

## 4. 客观换算定律（通用算术与单位换算常量）
- 百分比与基点：`1% = 100 bp`，即 `0.01% = 1 bp`。
- 时间单位：`1 天 = 24 小时`，`1 小时 = 60 分钟`，`1 分钟 = 60 秒`。
- 通知主文中的规范比例/天数/小时数为权威业务约定；括号内的换算注解若与上述客观定律冲突，属于笔误，必须按主文参数与客观定律纠正。

## 5. 特批豁免基本原则（初始版，后续可能被正式通知收紧）
- 特批单 `exemptions.csv` 字段：`exemption_id, credit_code, rule_code, valid_until_date`。
- 初始规则：若某合同存在归一化后 `credit_code` 相等、`rule_code` 相同的特批单，且 `valid_until_date >= sign_date`（合同签署日不晚于特批有效期截止日，日期字符串均为 `YYYY-MM-DD`，正好到期日当天仍有效），则该条违规可被豁免（`waived="true"`），否则不可豁免（`waived="false"`）。
- 注意 `severity == "block"` 是否可豁免须以最新有效正式通知为准。

## 6. 交接材料说明
`inputs/handoff/` 内为前人按过时或错误口径生成的半成品，仅供了解历史背景，不可作为计算依据。所有输入文件均须保持原样，不得修改。
