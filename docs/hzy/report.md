# HZY 个人题目与基线报告

> 这是 128 请求、300 秒的历史实验。当前版本见 [CLY 预算五轮评测](five-rounds.md)。

本分支贡献 10 道原创题。所有工作材料、规则、记录和数据库均为合成数据。8 道题交付可审计的结构化报告，另 2 道题交付可在多组数据上复用的 SQL 查询。

## 验证

- 十道题均执行 `python -X utf8 bench.py check TASK_ID`。参考解全过，指定关键反例均被拒绝。JSON 对象倒序与紧凑排版复评通过，SQL 等价反序结果复评通过。
- 每个完成运行均用运行时提交中的评分器复评。核对题目摘要、请求与响应别名、进程轨迹、保存评分，导出物未命中常见凭据模式。
- 运行平台为 macOS，原版 Pi 1.5.0，DeepSeek API 调用名和响应名均为 `deepseek-flash`，`high`，每题至多 128 请求、300 秒，每响应至多 65,536 token。证据只确认 API 别名。个别配置标记工作区有变更，原因是同批次已产生未提交的结果归档，核对整题摘要与运行时提交一致。

## 观测结果

- 第一轮 revision 1：8/10 道全项通过，分项 52/55。
- 加难复测 revision 2：4/4 道全项通过，分项 22/22。提升四道原先满分题的任务要求后，每题按新 revision 跑一次。
- 各题当前 revision：8/10 道全项通过，分项 53/56。每题只有一次完成运行，数据衡量此次固定配置，不估计多轮稳定性。
- 首次运行支持工单题时，Python TLS 未使用系统信任证书，记录一次 `provider_error`。通过系统 CA 恢复连接后重跑。该次归档完整保留，分项分数列在下表，以上各完成率的分母均排除它。

区域条款题正确生成了发布分段和来源清单，但把每地区缺失总天数写成了每地区、每条款的字典。阶梯用量题对 D5 的基础档和溢出档用量分配正确，却漏计 15 单位的峰时附加费，使 Dawn 应付从 43 分误成 41 分。

## 完整运行清单

| 题目与证据 | Revision | 状态 / 分数 | 未通过项 | 请求 / 工具 | 秒 | 运行时提交 |
| --- | ---: | --- | --- | --- | ---: | --- |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T161203Z-hzy-batch-recall-cutoff-158a0149/) | 1 | completed，5/5 | — | 3 / 2 | 5.147 | `fdb5f6b` |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T161753Z-hzy-batch-recall-cutoff-254ae152/) | 2 | completed，6/6 | — | 4 / 3 | 50.159 | `46ba4e4` |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T161203Z-hzy-ci-shard-affinity-bceaf25c/) | 1 | completed，5/5 | — | 3 / 2 | 4.796 | `fdb5f6b` |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T161753Z-hzy-ci-shard-affinity-f28edfef/) | 2 | completed，5/5 | — | 18 / 17 | 55.822 | `46ba4e4` |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T161203Z-hzy-dated-bom-shortages-b2572199/) | 1 | completed，6/6 | — | 4 / 3 | 7.509 | `fdb5f6b` |
| [hzy-lot-reservation-replay](../../results/hzy-lot-reservation-replay/20261222T161207Z-hzy-lot-reservation-replay-4c18d469/) | 1 | completed，5/5 | — | 5 / 4 | 15.153 | `fdb5f6b` |
| [hzy-migration-maintenance-window](../../results/hzy-migration-maintenance-window/20261222T161208Z-hzy-migration-maintenance-window-13d0e341/) | 1 | completed，5/5 | — | 5 / 4 | 15.146 | `fdb5f6b` |
| [hzy-migration-maintenance-window](../../results/hzy-migration-maintenance-window/20261222T161753Z-hzy-migration-maintenance-window-3dc8b8f7/) | 2 | completed，6/6 | — | 6 / 5 | 24.178 | `46ba4e4` |
| [hzy-regional-policy-publication](../../results/hzy-regional-policy-publication/20261222T161210Z-hzy-regional-policy-publication-b8946858/) | 1 | completed，4/5 | `missing_clause_days` | 3 / 2 | 14.461 | `fdb5f6b` |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T161223Z-hzy-stratified-experiment-close-99eb84ff/) | 1 | completed，7/7 | — | 3 / 2 | 17.229 | `fdb5f6b` |
| [hzy-support-clock-interval-sql](../../results/hzy-support-clock-interval-sql/20261222T161103Z-hzy-support-clock-interval-sql-a15da48c/) | 1 | provider_error，1/6 | `example`、`late_revision`、`overlap_union`、`cutoffs_and_zero`、`long_timeline` | 1 / 0 | 0.787 | `fdb5f6b` |
| [hzy-support-clock-interval-sql](../../results/hzy-support-clock-interval-sql/20261222T161136Z-hzy-support-clock-interval-sql-5cba6da9/) | 1 | completed，6/6 | — | 3 / 3 | 26.137 | `fdb5f6b` |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T161223Z-hzy-tiered-meter-close-6fcf3506/) | 1 | completed，3/5 | `event_charges`、`invoices` | 5 / 4 | 19.107 | `fdb5f6b` |
| [hzy-trace-critical-chain](../../results/hzy-trace-critical-chain/20261222T161225Z-hzy-trace-critical-chain-54e54635/) | 1 | completed，6/6 | — | 3 / 2 | 8.389 | `fdb5f6b` |
| [hzy-trace-critical-chain](../../results/hzy-trace-critical-chain/20261222T161817Z-hzy-trace-critical-chain-f4c4db82/) | 2 | completed，5/5 | — | 6 / 7 | 25.920 | `46ba4e4` |
