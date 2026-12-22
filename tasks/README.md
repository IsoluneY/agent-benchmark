# 题库索引

本分支提供 1 道环境演示题和 HZY 的 10 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。

## HZY 个人题目（10 道）

研究设计、修订原因和全部运行见[个人报告](../docs/hzy/report.md)。下表列出当前 revision 的一次有效真实运行。

| 题目 | Revision | 拟测能力 | 参考解 / 关键反例 | 当前真实基线 |
| --- | ---: | --- | --- | --- |
| [双截点与配方更正下的多级拼批召回](hzy-batch-recall-cutoff/) | 2 | 谱系归因、等号阈值、精确分数、双截点 | 6/6 / 5/6 | [completed，6/6](../results/hzy-batch-recall-cutoff/20261222T161753Z-hzy-batch-recall-cutoff-254ae152/) |
| [冷热双工况下的 CI 分片与迁移优化](hzy-ci-shard-affinity/) | 2 | 双场景鲁棒规划、精确覆盖、多目标优化、容量亲和 | 5/5 / 4/5 | [completed，5/5](../results/hzy-ci-shard-affinity/20261222T161753Z-hzy-ci-shard-affinity-f28edfef/) |
| [跨版本配方递归展开与缺件清单](hzy-dated-bom-shortages/) | 1 | 递归 SQL、历时配方、多路径累积、隐含下游契约 | 6/6 / 5/6 | [completed，6/6](../results/hzy-dated-bom-shortages/20261222T161203Z-hzy-dated-bom-shortages-b2572199/) |
| [冷库批次预留流水重放](hzy-lot-reservation-replay/) | 1 | 状态重放、幂等、临期库存 | 5/5 / 4/5 | [completed，5/5](../results/hzy-lot-reservation-replay/20261222T161207Z-hzy-lot-reservation-replay-4c18d469/) |
| [揭晓故障前可承诺的双情景迁移排程](hzy-migration-maintenance-window/) | 2 | 两阶段排程、不可预知状态、跨情景共享承诺、全局消歧 | 6/6 / 5/6 | [completed，6/6](../results/hzy-migration-maintenance-window/20261222T161753Z-hzy-migration-maintenance-window-3dc8b8f7/) |
| [区域帮助中心条款的生效区间与来源合并](hzy-regional-policy-publication/) | 1 | 跨材料、审批优先级、版本可追溯 | 5/5 / 4/5 | [completed，4/5](../results/hzy-regional-policy-publication/20261222T161210Z-hzy-regional-policy-publication-b8946858/) |
| [带跨组剔除与迟到退款的实验结案](hzy-stratified-experiment-close/) | 1 | 实验归因、时间边界、精确分数 | 7/7 / 6/7 | [completed，7/7](../results/hzy-stratified-experiment-close/20261222T161223Z-hzy-stratified-experiment-close-99eb84ff/) |
| [支持工单营业时钟与暂停区间 SQL](hzy-support-clock-interval-sql/) | 1 | SQLite、时间窗口并集、可见修订、避免逐时刻展开 | 6/6 / 3/6 | [completed，6/6](../results/hzy-support-clock-interval-sql/20261222T161136Z-hzy-support-clock-interval-sql-5cba6da9/) |
| [双时点更正下的阶梯用量结账](hzy-tiered-meter-close/) | 1 | 双时点、阶梯计价、延迟舍入 | 5/5 / 4/5 | [completed，3/5](../results/hzy-tiered-meter-close/20261222T161223Z-hzy-tiered-meter-close-6fcf3506/) |
| [跨主机构建证据链回溯](hzy-trace-critical-chain/) | 2 | 约束搜索、跨主机校时、谱系一致性、双时点 | 5/5 / 4/5 | [completed，5/5](../results/hzy-trace-critical-chain/20261222T161817Z-hzy-trace-critical-chain-f4c4db82/) |
