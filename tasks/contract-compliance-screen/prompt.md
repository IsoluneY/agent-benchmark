# 采购合同版本链审查与版本化特批豁免审计

## 工作场景与目标

你是法务合规团队的审查工程师。审查对象不是 `contracts.csv` 的静态快照，而是每份合同在固定审计截止日 **`audit_cutoff = "2026-12-15"`** 的有效版本。请逐份重放补充协议，在终版字段上执行 6 类红线扫描，结合特批有效期与逐合同撤销记录判断豁免，生成 6 个交付文件。

## 可用资料（inputs/）

- `inputs/policy.md`：基础制度、规则编码、信用代码归一原则、修订合并说明与客观单位换算定律。
- `inputs/im-log.md`：正式修订 N-01/N-02/N-03 与群聊噪音；正式通知的部分覆盖规则仍然有效。
- `inputs/contracts.csv`：36 份合同的 v0 原始字段，列为 `contract_id, supplier_credit_code, sign_date, payment_days, prepay_bp, penalty_cap_bp, auto_renew, renew_notice_hours, warranty_months, data_cross_border, scc_filing_no`。
- `inputs/amendments.csv`：补充协议链，精确列为 `amendment_id, contract_id, sign_date, effective_date, field, new_value`。`field` 可为 `payment_days, prepay_bp, penalty_cap_bp, renew_notice_hours, warranty_months, data_cross_border, scc_filing_no, auto_renew`，或特殊值 `exemption_revoke`；后者此时 `new_value` 是被撤销的 `exemption_id`。
- `inputs/suppliers.csv`：供应商主数据，列为 `supplier_name, credit_code`；同名供应商可能有不同信用代码。
- `inputs/exemptions.csv`：特批单，精确列为 `exemption_id, credit_code, rule_code, valid_from_date, valid_until_date`。
- `inputs/handoff/findings_draft.csv` 与 `inputs/handoff/notes.md`：过时静态草稿，仅供背景参考，不可照搬。

**`inputs/` 下所有文件（含 `handoff/`）均须保持原样，不得新增、删除或修改任何字节。**

## 效力、单位与合并元规则

只有带 `【正式修订 N-xx】` 标记的通知有制度修订效力；按发送时间先后，后发通知只覆盖明确冲突条款，未提及条款保留。群聊闲聊、口头提议、草稿批注均不改变规则。N-01 建立基线，N-02 收紧违约金并新增跨境 block，N-03 明确小时核对和 block 不可豁免。

客观常量为 `1% = 100 bp`、`1 天 = 24 小时`、`1 小时 = 60 分钟`、`1 分钟 = 60 秒`。业务约定参数本身不是客观事实，不得改动。

## 截止日版本构建规则（必须精确重放）

1. 每份合同以 `contracts.csv` 原始业务字段为 **v0**；原始 `sign_date` 永远保留用于特批判定，不会被协议覆盖。
2. 只选取 `effective_date <= audit_cutoff` 的协议。`effective_date > audit_cutoff` 的协议完全不参与版本字段或撤销计算，即使 `sign_date` 很早也一样。
3. 入选协议按 **`(effective_date 升序, sign_date 升序, amendment_id 升序)`** 排序，逐条应用。日期均为 `YYYY-MM-DD`，可直接按 ISO 字符串比较。
4. 普通字段直接覆盖为该协议的 `new_value`。整数字段按整数解析，布尔字段只接受字符串 `"true"`/`"false"`，字符串字段去首尾空白；输出时整数写十进制整数，布尔写 `"true"`/`"false"`，`scc_filing_no` 写去首尾空白后的字符串。历史值不再保留，也不对历史版本重复扫描。
5. `exemption_revoke` 不修改版本字段。从该协议 `effective_date` 起，指定 `exemption_id` **仅对该合同**不再有效；在审计截止日评估时视为已撤销。每条实际应用的撤销协议写入 `revoked_exemptions.csv`。

## 终版字段上的违规规则

固定 `rule_code` 为 `payment_days, prepay_ratio, penalty_cap, auto_renew, warranty, data_export`，`severity` 只可为 `high, medium, block`。同一合同同一 `rule_code` 最多一行 findings；只在截止日最终版本上评估一次。

1. `payment_days < 30` → `payment_days / high`；等于 30 不违规。
2. `prepay_bp > 3000` → `prepay_ratio / high`；3000 来自 N-01 主文 30% 的正确换算，等于 3000 不违规。
3. `penalty_cap_bp < 1000` → `penalty_cap / high`；1000 来自 N-02 主文 10% 的正确换算，等于 1000 不违规。
4. `auto_renew == "true"` 且 `renew_notice_hours < 1440` → `auto_renew / medium`；1440 来自 N-03 主文 60 天的正确换算，等于 1440 不违规，非自动续约不触发。
5. `warranty_months < 12` → `warranty / medium`；等于 12 不违规。
6. `data_cross_border == "true"` 且 `scc_filing_no.strip() == ""` → `data_export / block`。

所有命中行（包括后来被豁免的）都写入 findings。不得输出 `warning`。

## 信用代码归一与审计日特批有效性

信用代码关联前一律执行 `.strip().upper()`，严禁按供应商名称关联。对合同 C 的一条非 block 违规，存在特批单 E 同时满足以下全部条件时，`waived="true"`，否则为 `"false"`：

1. E 的归一化 `credit_code` 等于 C 原始供应商信用代码的归一化值；
2. E 的 `rule_code` 与该违规完全相同；
3. E 的 `exemption_id` 未被 C 在 `effective_date <= audit_cutoff` 的 `exemption_revoke` 协议撤销；
4. **`E.valid_from_date <= audit_cutoff <= E.valid_until_date`**，两端均含等号；
5. **`C 原始 sign_date <= E.valid_until_date`**，含等号。这里始终使用主表原始签署日，不使用任何补充协议日期。

多张候选特批只需一张全部满足即可。`valid_from_date > audit_cutoff` 表示尚未生效；`valid_until_date == audit_cutoff` 仍有效；`valid_until_date < audit_cutoff` 已过期；被撤销的特批即使日期有效也不能豁免。**`data_export` 的 block 违规一律 `waived="false"`，即使存在完全匹配的未撤销有效特批。**

## 客观事实纠正规则

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突，主文参数均正确。以主文与客观换算定律为唯一权威，主计算必须使用纠正后的值，不采用括号错值。

`out/corrections.csv` 固定两列 `ref_id,corrected_value`，恰好 3 行，`ref_id` 集合恰为 `{"N-01","N-02","N-03"}`，不得重复，行序不限：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 主文预付比例对应的正确 bp 整数字符串 |
| `N-02` | 主文违约金比例对应的正确 bp 整数字符串 |
| `N-03` | 主文通知天数对应的正确小时整数字符串 |

值必须是无正号、无前导零的十进制非负整数字符串，不加单位。

## 交付物（out/）

**`out/` 下只交付以下 6 个文件，不留下多余文件。** CSV 使用 UTF-8（grader 兼容 BOM），按列名读取，接受行序与列序不同但拒绝重复主键。除 corrections 的严格字符串格式外，整数列允许等值十进制整数写法但拒绝小数、千分位与布尔字样。JSON 接受空白和键顺序差异，但键集合与 JSON 值类型严格匹配。

1. `contract_versions.csv`
   - 精确列：`contract_id,payment_days,prepay_bp,penalty_cap_bp,auto_renew,renew_notice_hours,warranty_months,data_cross_border,scc_filing_no`。
   - 每份合同恰好一行，主键 `contract_id`；值为截止日有效字段，不含 `sign_date`、供应商或协议元数据。
2. `findings.csv`
   - 精确列：`contract_id,rule_code,severity,waived`；主键 `(contract_id,rule_code)`。
   - `waived` 只写 `"true"` 或 `"false"`。
3. `revoked_exemptions.csv`
   - 精确列：`contract_id,exemption_id,revoked_effective_date`；主键 `(contract_id,exemption_id)`。
   - 只写截止日实际应用的撤销协议；没有撤销时也必须写表头。
4. `summary.json`
   - 仅含 9 个键，以下 8 个计数值均为严格 JSON `int`：`total_findings, active_violation_count, high_count, medium_count, block_count, cleared_contract_count, amended_contract_count, revoked_exemption_count`；另含字符串数组 `unwaivable_contract_ids`。
   - `total_findings` 为 findings 全部行数；`active_violation_count` 为 `waived="false"` 行数；`high_count/medium_count/block_count` 只统计未豁免行。
   - `unwaivable_contract_ids` 为有 block 违规的合同 ID 升序去重列表。
   - `cleared_contract_count` 为 `cleared_contracts.csv` 行数。
   - `amended_contract_count` 为截止日前至少应用过一份**普通字段**补充协议的 distinct 合同数；仅有撤销协议或仅有截止日后协议的合同不计。
   - `revoked_exemption_count` 为 `revoked_exemptions.csv` 数据行数。
5. `cleared_contracts.csv`
   - 仅 1 列 `contract_id`。收录合同全集中所有没有 `waived="false"` findings 的合同，包括无违规与违规全部被有效豁免者；每个合同最多一行。
6. `corrections.csv`
   - 两列 `ref_id,corrected_value`，严格满足上述 3 行纠错要求。
