# 生成仓库发运对账交接包

你在给结算同事交接 11 月 30 日的仓库发运费用。当前目录的 `inputs/` 包含承运人报价、仓库调度历史、临时结算规则和晚到的复核备忘录。请保持 `inputs/` 原样，在当前目录下交付 `out/reconciliation.csv` 和 `out/summary.json`。两份文件使用 UTF-8。

先阅读 `inputs/runbook.md` 和 `inputs/review-note.md`，再据此处理 `inputs/quotes.csv` 与 `inputs/dispatch.csv`。复核备忘录列出的修订条款优先于临时结算规则。两个 CSV 的行顺序均无业务含义。

`out/reconciliation.csv` 的列依次为 `shipment_id,depot,status,approved_cents`。每个报价号一行，按 `shipment_id` 升序排列。`depot` 使用规则中的统一代码。`status` 取 `pay`、`review` 或 `not_dispatched`。`approved_cents` 为非负整数分，只对 `pay` 记录填写可付款金额，其他记录填 `0`。

`out/summary.json` 是对象，仅包含 `cutoff_utc`、`counts`、`payable_cents`、`unmatched_dispatch_ids`。`cutoff_utc` 写成 `YYYY-MM-DDTHH:MM:SSZ`。`counts` 是对象，包含三个状态的整数行数。`payable_cents` 是全部可付款金额的整数分合计。`unmatched_dispatch_ids` 列出截至截止时刻最新状态为 `dispatched`、且没有承运人报价的发运号，升序排列。
