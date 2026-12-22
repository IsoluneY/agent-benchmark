# 题库索引

目前提供 1 道环境演示题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。

## HZY 个人题目（10 道）

| 题目 ID | 拟测能力 | 交付物 | 参考解 / 关键反例 | 真实基线 |
| --- | --- | --- | --- | --- |
| [hzy-batch-recall-cutoff](hzy-batch-recall-cutoff/) | 多级拼批、同来源去重、跨截点退货 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-ci-shard-affinity](hzy-ci-shard-affinity/) | 初始化共享、套件互斥、三级目标分片 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-dated-bom-shortages](hzy-dated-bom-shortages/) | 双日期配方、递归乘数、重复路径、分厂库存 | 可复用 SQLite 查询 | 6/6 / 5/6 | 待运行 |
| [hzy-lot-reservation-replay](hzy-lot-reservation-replay/) | 临期、冻结、全量拆批、撤销入账和幂等 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-migration-maintenance-window](hzy-migration-maintenance-window/) | 工单依赖、窗口冻结、共享人力与全局排程 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-regional-policy-publication](hzy-regional-policy-publication/) | 多来源审批、区域覆盖、显式撤回与来源追踪 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-stratified-experiment-close](hzy-stratified-experiment-close/) | 跨组账号、迟到退款、随访窗口和精确分层差 | 结构化 JSON 工作产物 | 7/7 / 6/7 | 待运行 |
| [hzy-support-clock-interval-sql](hzy-support-clock-interval-sql/) | 工单截点、迟到修订、营业与暂停区间并集 | 可复用 SQLite 查询 | 6/6 / 3/6 | 待运行 |
| [hzy-tiered-meter-close](hzy-tiered-meter-close/) | 迟到更正、当地日、分段计价、期末舍入 | 结构化 JSON 工作产物 | 5/5 / 4/5 | 待运行 |
| [hzy-trace-critical-chain](hzy-trace-critical-chain/) | 时钟漂移、重试去重、DAG 关键链与忙碌并集 | 结构化 JSON 工作产物 | 6/6 / 5/6 | 待运行 |
