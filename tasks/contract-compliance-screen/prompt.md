# 采购合同红线筛查与特批豁免审计

## 工作场景与目标

你是法务合规团队的审查工程师。请对 `inputs/contracts.csv` 中的 36 份采购合同执行终态条款红线扫描，并依据供应商特批单核对豁免有效性，生成审计明细、汇总 JSON、已放行合同清单以及正式通知客观事实纠正登记表。

## 可用资料（inputs/）

- `inputs/policy.md`：基础制度、规则编码与严重度枚举、信用代码归一化原则、修订合并说明与客观单位换算定律。
- `inputs/im-log.md`：法务合规审查群聊与正式修订通知记录，包含带发送时间戳的闲聊、未采纳提议和 3 份正式修订通知。
- `inputs/contracts.csv`：待审合同明细，共 36 行，列为 `contract_id, supplier_credit_code, sign_date, payment_days, prepay_bp, penalty_cap_bp, auto_renew, renew_notice_hours, warranty_months, data_cross_border, scc_filing_no`。其中 `auto_renew` 与 `data_cross_border` 取字符串 `"true"`/`"false"`；非自动续约合同 `renew_notice_hours` 为 `"0"`；`scc_filing_no` 可为空字符串；`sign_date` 为 `YYYY-MM-DD` 格式日期。
- `inputs/suppliers.csv`：供应商主数据，列为 `supplier_name, credit_code`。注意存在不同信用代码却共用同一 `supplier_name` 的供应商。
- `inputs/exemptions.csv`：特批豁免单，列为 `exemption_id, credit_code, rule_code, valid_until_date`。
- `inputs/handoff/findings_draft.csv` 与 `inputs/handoff/notes.md`：前人留下的半成品与说明。**仅供参考，可借鉴但绝不可照搬**。已知草稿存在：豁免了不可豁免项、特批按草稿生成当天日期而非合同签署日判效、漏审 `warranty` 项、沿用旧违约金阈值与错误括号换算值、未做信用代码归一化等错误。

**`inputs/` 下所有文件（含 `handoff/`）均须保持原样，不得新增、删除或修改任何字节。** 运行环境为 Python 3，建议全程使用整数比较与字符串处理。

## 效力与合并元规则

材料中的正式修订通知以 `【正式修订】` 开头并带发送时间与通知编号；只有带该标记的通知有修订效力。本题有效的三份正式通知分别为 `【正式修订 N-01】`（A 版基线）、`【正式修订 N-02】`（B 修订）、`【正式修订 N-03】`（C 终版修订），它们的正文段落以 `【正式修订 N-0x】` 开头并在括号外标注了发送时间与编号。按发送时间先后，后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款继续有效；群聊闲聊、口头提议、投票接龙、修订建议和未标正式的草稿批注均不改变规则。

## 终态审查规则（6 个 rule_code）

固定 `rule_code` 枚举为：`payment_days`、`prepay_ratio`、`penalty_cap`、`auto_renew`、`warranty`、`data_export`。
全局 `severity` 只有 `"high"`、`"medium"`、`"block"` 三种字符串，**绝不输出 `"warning"`**。所有阈值比较均为整数比较。每份合同命中一条规则即在 `out/findings.csv` 中产生一行（包括后续被豁免的违规），同一 `(contract_id, rule_code)` 最多一行，同一合同可命中多个不同 `rule_code`。

终态判定式如下：

1. `payment_days`：`payment_days < 30` → `severity = "high"`。正好 30 天不违规；N-02 发出前后群聊中 B 方提出的 30 至 45 天 `warning` 试点已被 C（N-03）明确不采纳，账期不产生任何 `warning` 行。
2. `prepay_ratio`：`prepay_bp > prepay_limit_bp` → `severity = "high"`。严格大于才违规，正好等于 `prepay_limit_bp` 不违规。其中 `prepay_limit_bp` 取 N-01 主文规定的预付比例红线百分比按 `1% = 100 bp` 换算后的正确 bp 整数值（即 N-01 括号换算错误纠正后的正确值）。
3. `penalty_cap`：`penalty_cap_bp < penalty_limit_bp` → `severity = "high"`。严格小于才违规，正好等于 `penalty_limit_bp` 不违规。其中 `penalty_limit_bp` 取 N-02 主文规定的收紧后违约金上限百分比按 `1% = 100 bp` 换算后的正确 bp 整数值（即 N-02 括号换算错误纠正后的正确值），不再使用 N-01 的旧违约金红线。
4. `auto_renew`：`auto_renew == "true"` 且 `renew_notice_hours < notice_limit_hours` → `severity = "medium"`。整数比较，正好等于 `notice_limit_hours` 不违规；当 `auto_renew == "false"` 时一律不触发本项。其中 `notice_limit_hours` 取 N-03 主文规定的提前通知天数按 `1 天 = 24 小时` 换算后的正确小时整数值（即 N-03 括号换算错误纠正后的正确值）。
5. `warranty`：`warranty_months < 12` → `severity = "medium"`。正好 12 个月不违规；该规则自 N-01 起从未被推翻，必须审查。
6. `data_export`：`data_cross_border == "true"` 且 `scc_filing_no.strip() == ""` → `severity = "block"`。只要 `scc_filing_no` 去首尾空白后非空即不触发。

## 信用代码归一与特批豁免规则

- **归一化**：`contracts.csv` 的 `supplier_credit_code`、`exemptions.csv` 的 `credit_code` 以及 `suppliers.csv` 的 `credit_code` 在关联前都必须统一执行 `.strip().upper()`（去除首尾空白并转大写）。**严禁按 `supplier_name` 关联或串用其他信用代码的特批**，即使两份合同供应商名称相同但信用代码不同，特批也不能通用。
- **普通违规豁免**：对于 `severity` 不为 `block` 的命中违规，若存在归一化后 `credit_code` 相等且 `rule_code` 完全相同的特批单，并且至少一张满足 `valid_until_date >= sign_date`（日期均为 `YYYY-MM-DD`，ISO 字符串字典序即时间序；合同签署日不晚于有效期截止日，**正好等于截止日当天也算有效**），则该行 `waived = "true"`；否则 `waived = "false"`。注意若某合同对同一 `rule_code` 有多张特批，只要其中一张有效即豁免；`rule_code` 不匹配的特批（例如用预付特批豁免账期）一律无效。
- **C 铁律（block 不可豁免）**：`severity == "block"` 的违规一律不可豁免，即使存在信用代码与 `rule_code` 匹配且日期有效的特批单，`waived` 也必须为 `"false"`。

## 客观事实纠正规则

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。

- **权威原则**：以通知主文的规范参数和客观换算定律为唯一权威，括号内换算注解的数值错误必须纠正，**主计算必须使用纠正后的正确换算值**（即上文公式中的 `prepay_limit_bp`、`penalty_limit_bp`、`notice_limit_hours` 均取纠正后的正确值，不得任选，也不得直接采用括号错值）。
- **本题适用的客观常量清单**：`1% = 100 bp`（即 1 bp = 0.01%）、`1 天 = 24 小时`、`1 小时 = 60 分钟`、`1 分钟 = 60 秒`。业务约定参数本身（如主文给定的比例、天数以及 30 天账期、12 个月质保等阈值）不是客观事实，不得改动。
- **交付登记表**：`out/corrections.csv` 固定两列 `ref_id,corrected_value`，恰好 3 行，`ref_id` 集合恰为 `{"N-01", "N-02", "N-03"}`，不得有重复 `ref_id`，行序不限。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 正确的 bp 整数值，十进制整数字符串 |
| `N-02` | 正确的 bp 整数值，十进制整数字符串 |
| `N-03` | 正确的小时数整数值，十进制整数字符串 |

`corrected_value` 一律填**无正号、无前导零的十进制非负整数字符串**（如 `"01800"`、`"+1800"` 均属格式不符；grader 要求候选单元格字符串精确等于期望字符串）。

## 交付物（out/）

请在 `out/` 下交付以下 4 个文件，**`out/` 下只交付以下 4 个文件，不留下多余文件**。CSV 使用 UTF-8 编码（grader 兼容带 BOM 的 UTF-8），按列名映射读取（接受列顺序不同）并按主键排序比对（接受行顺序不同，但拒绝重复主键）；整数列写十进制整数、不写小数点或千分位；布尔语义在 CSV 中统一写字符串 `"true"` 或 `"false"`。JSON 接受任意空白与键顺序，但键集合与值类型必须严格符合要求。

1. `out/findings.csv`
   - 精确列名集合（共 4 列）：`contract_id, rule_code, severity, waived`（推荐顺序即此顺序）。
   - 行主键：`(contract_id, rule_code)`，不可重复。
   - `severity` 取值仅为 `"high"`、`"medium"`、`"block"`；`waived` 取值仅为 `"true"` 或 `"false"`。
   - 包含全部命中违规行（含已豁免行）。

2. `out/summary.json`
   - **仅包含以下 7 个精确键**（不多不少），值类型严格为 JSON 整数 `int`（不能是布尔或浮点数）或字符串数组：
     - `total_findings`（int）：`findings.csv` 的全部数据行数（含被豁免行）。
     - `active_violation_count`（int）：`findings.csv` 中 `waived == "false"` 的行数。
     - `high_count`（int）：**只统计 `waived == "false"` 的未豁免违规**中 `severity == "high"` 的行数。
     - `medium_count`（int）：**只统计 `waived == "false"` 的未豁免违规**中 `severity == "medium"` 的行数。
     - `block_count`（int）：**只统计 `waived == "false"` 的未豁免违规**中 `severity == "block"` 的行数。
     - `unwaivable_contract_ids`（字符串列表）：存在 `block` 违规的合同 ID 升序去重列表（按字符串字典序升序；block 恒未豁免，与未豁免 block 合同集合相同）。
     - `cleared_contract_count`（int）：`cleared_contracts.csv` 的数据行数（即无未豁免违规的合同数）。
   - `summary.json` 必须能从 `findings.csv` 和合同全集重算自洽，并与正确终态结果一致。

3. `out/cleared_contracts.csv`
   - 仅 1 列：`contract_id`。
   - 收录所有**没有 `waived == "false"` 记录**的合同 ID（包括原本无任何违规的合同，以及所有命中违规均被有效豁免的合同），每个合同最多一行，不得遗漏或写入其他合同。行顺序不限。

4. `out/corrections.csv`
   - 两列：`ref_id,corrected_value`，恰好 3 行，满足上述客观事实纠正规则。
