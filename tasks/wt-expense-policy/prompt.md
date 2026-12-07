# 跨币种差旅报销审核交接包

## 工作场景与目标

财务需要将多币种申请、审批名单与每日额度合并成可支付交接包。重点是先去重再判断审批与类别，以及换算后逐人逐日限额。

## 可用资料与环境

- `inputs/approvals.json`
- `inputs/claims.json`
- `inputs/policy.json`
- `inputs/rates.json`

材料均为原创合成的固定JSON，无需联网。工作区支持Python标准库和终端工具；采用何种工具或算法不限。

## 业务规则

按 claim id 升序处理。receipt 首次出现后即占用编号（即使被拒），后续同编号先判 duplicate；非重复但 id 不在 approved 判 unapproved；已批准但 category 不在 daily_cap_cents 判 excluded；其余 status=paid，含额度耗尽后支付0的情形。将 amount_minor 乘 rates 中汇率，按十进制四舍五入（恰为0.5分时向上取整）到人民币分，再应用每个 (person,day,category) 的每日累计上限。各输入币种均以最小货币单位计价，例如 USD 100 表示1美元，rates 的7.2表示1美分=7.2人民币分。处理顺序按 id 升序；交付行序不限。

## 完成条件

交付两份 UTF-8 文件：

1. `out/reimbursement.csv`：表头严格为 `claim,pay_cents,status`，每笔申请恰好一行，行序不限；`pay_cents` 是非负十进制整数人民币分。
2. `out/summary.json`：`{"total_cents":整数,"counts":{"paid":整数,"duplicate":整数,"unapproved":整数,"excluded":整数}}`。四种状态即使数量为0也要列出；总额与CSV一致。

CSV允许标准引号和UTF-8 BOM，JSON键序与空白不限。不要改动或增加 `inputs/` 文件；脚本和中间文件可放工作区其他位置。
