# HZY 十题 · CLY 预算五轮评测

当前版本 **42/50 次全项通过**，分项 **274/290**。按题计，0 道五轮全败、6 道五轮全过，4 道结果有波动。CLY 同预算为 **25/50**，本组全项通过率高 34 个百分点。两组的任务类型和运行平台不同，这些成绩只描述各自固定题集。

## 固定条件和修订

- Pi 1.5.0、DeepSeek Flash API 别名、high、每题 256 次请求与 900 秒，每响应上限 65,536 token。HZY 为 macOS / Bash，CLY 为 Windows / PowerShell。完成运行的响应均核对了 deepseek-flash 别名。
- 十题均提升 revision，参考解、关键反例与产物验收通过。三道 SQL 题由内存 SQLite 在多套数据上只读执行，结构化报告题按可信结果复评。
- 首批新版本为 31/50。配方查询和 CI 分片均 5/5，后分别试验指数路径压缩与单节点故障重派。正式配方题保留五轮已齐的 revision 2，规模版的 4 次完成和 1 次中止单列。拼批召回、分层实验和阶梯账单出现输出口径理解不一致，随后明确可见配方的空值语义、首曝字段类型与每日峰时，分别新增最小触发集、逐租户敏感性及跨日阶梯额度。除已停止的补充规模版外，修订版均复测五轮，其他版本独立列出，不混入最终 50 次。
- 本次新增 77 条归档，其中 74 条有效试验，3 条接口工程异常或补充试验中止。接口异常保留并在同一轮重跑，两类记录均排除出成绩分母。更早的 128 请求、300 秒批次见[历史报告](report.md)。
- 已按运行时提交核对题目摘要、配置及证据，使用该提交的可信评分器重新检查导出的实际交付。部分实验被记录为工作区有变更，源于运行和导出生成了本地日志，题目哈希与对应提交一致。

- 当前版本每轮中位请求数为 6，中位耗时为 57.0 秒。900 秒是上限，原始每轮的耗时和请求见归档。

## 当前版本逐轮结果

| 题目 | Revision | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 第 5 轮 | 全项通过 | 失分项 |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- |
| [hzy-batch-recall-cutoff](../../tasks/hzy-batch-recall-cutoff/) | 4 | [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164328Z-hzy-batch-recall-cutoff-b68cdae8/) | [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164425Z-hzy-batch-recall-cutoff-2ed2630e/) | [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164519Z-hzy-batch-recall-cutoff-b06d9ada/) | [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164622Z-hzy-batch-recall-cutoff-02dc7fb8/) | [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164744Z-hzy-batch-recall-cutoff-a829f0e1/) | 5/5 | — |
| [hzy-ci-shard-affinity](../../tasks/hzy-ci-shard-affinity/) | 4 | [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T163844Z-hzy-ci-shard-affinity-a738e283/) | [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T163932Z-hzy-ci-shard-affinity-bd11e376/) | [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164031Z-hzy-ci-shard-affinity-4dc3846d/) | [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164133Z-hzy-ci-shard-affinity-19ffa320/) | [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164233Z-hzy-ci-shard-affinity-87997257/) | 5/5 | — |
| [hzy-dated-bom-shortages](../../tasks/hzy-dated-bom-shortages/) | 2 | [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163024Z-hzy-dated-bom-shortages-86d178c2/) | [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163131Z-hzy-dated-bom-shortages-1d008092/) | [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163223Z-hzy-dated-bom-shortages-13fc0c76/) | [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163248Z-hzy-dated-bom-shortages-19925b69/) | [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163345Z-hzy-dated-bom-shortages-68864d20/) | 5/5 | — |
| [hzy-lot-reservation-replay](../../tasks/hzy-lot-reservation-replay/) | 2 | [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163024Z-hzy-lot-reservation-replay-1cbfd6d0/) | [completed 5/5](../../results/hzy-lot-reservation-replay/20261222T163114Z-hzy-lot-reservation-replay-38de24d7/) | [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163204Z-hzy-lot-reservation-replay-eb502d59/) | [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163311Z-hzy-lot-reservation-replay-c1926b71/) | [completed 5/5](../../results/hzy-lot-reservation-replay/20261222T163404Z-hzy-lot-reservation-replay-9a95dbd4/) | 2/5 | visible_revisions ×3 |
| [hzy-migration-maintenance-window](../../tasks/hzy-migration-maintenance-window/) | 3 | [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163024Z-hzy-migration-maintenance-window-22041352/) | [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163125Z-hzy-migration-maintenance-window-42d8d7eb/) | [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163255Z-hzy-migration-maintenance-window-b8cb1b9a/) | [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163425Z-hzy-migration-maintenance-window-228f6463/) | [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163546Z-hzy-migration-maintenance-window-d715d77f/) | 5/5 | — |
| [hzy-regional-policy-publication](../../tasks/hzy-regional-policy-publication/) | 2 | [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163522Z-hzy-regional-policy-publication-54196c7b/) | [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163608Z-hzy-regional-policy-publication-41e7f6eb/) | [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163634Z-hzy-regional-policy-publication-aaa4be7e/) | [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163700Z-hzy-regional-policy-publication-72833c08/) | [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163737Z-hzy-regional-policy-publication-d97b1f73/) | 5/5 | — |
| [hzy-stratified-experiment-close](../../tasks/hzy-stratified-experiment-close/) | 3 | [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164328Z-hzy-stratified-experiment-close-661180fe/) | [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164441Z-hzy-stratified-experiment-close-f1961d11/) | [completed 2/7](../../results/hzy-stratified-experiment-close/20261222T164551Z-hzy-stratified-experiment-close-b5607e49/) | [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164709Z-hzy-stratified-experiment-close-0e47ca02/) | [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164757Z-hzy-stratified-experiment-close-70195c00/) | 4/5 | status ×1、enrolled ×1、cluster_ledger ×1、effects ×1、leave_one_tenant_out ×1 |
| [hzy-support-clock-interval-sql](../../tasks/hzy-support-clock-interval-sql/) | 2 | [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163024Z-hzy-support-clock-interval-sql-d1d9a557/) | [completed 4/6](../../results/hzy-support-clock-interval-sql/20261222T163141Z-hzy-support-clock-interval-sql-486f731b/) | [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163255Z-hzy-support-clock-interval-sql-47fc3dcb/) | [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163401Z-hzy-support-clock-interval-sql-5cfa3f66/) | [completed 4/6](../../results/hzy-support-clock-interval-sql/20261222T163546Z-hzy-support-clock-interval-sql-4b2eeed3/) | 3/5 | example ×2、limits ×2 |
| [hzy-tiered-meter-close](../../tasks/hzy-tiered-meter-close/) | 3 | [completed 2/5](../../results/hzy-tiered-meter-close/20261222T164328Z-hzy-tiered-meter-close-ddfe8c77/) | [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164514Z-hzy-tiered-meter-close-b91d205a/) | [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164621Z-hzy-tiered-meter-close-45b396f7/) | [completed 4/5](../../results/hzy-tiered-meter-close/20261222T164730Z-hzy-tiered-meter-close-0a1b653f/) | [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164926Z-hzy-tiered-meter-close-1f8f0b9c/) | 3/5 | payable_delta ×2、preclose ×1、final ×1 |
| [hzy-trace-critical-chain](../../tasks/hzy-trace-critical-chain/) | 3 | [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163522Z-hzy-trace-critical-chain-ac3240fa/) | [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163551Z-hzy-trace-critical-chain-023db027/) | [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163611Z-hzy-trace-critical-chain-68b8698e/) | [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163644Z-hzy-trace-critical-chain-2c2d5ed4/) | [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163712Z-hzy-trace-critical-chain-61eeb7e6/) | 5/5 | — |

## 复现

从每份 config.json 的 revision.commit 检出独立工作区，安装 README 的锁定依赖，执行 python -X utf8 bench.py baseline TASK_ID，再用 bench.py export 归档。历史提交内已记录该轮 256/900 预算，提交到团队的分支恢复通用基线。实验提交为 57dcbb9、c4dfb2b、ced5011、e6119e3。

## 历史版本与接口异常

| 运行证据 | Revision | 轮次 | 状态 / 分数 | 运行提交 |
| --- | ---: | ---: | --- | --- |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T163522Z-hzy-batch-recall-cutoff-273719bf/) | 3 | 1 | completed 3/5 | c4dfb2b |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T163613Z-hzy-batch-recall-cutoff-7ed39d97/) | 3 | 2 | completed 3/5 | c4dfb2b |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T163649Z-hzy-batch-recall-cutoff-29251271/) | 3 | 3 | completed 3/5 | c4dfb2b |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T163751Z-hzy-batch-recall-cutoff-d3f5a3f4/) | 3 | 4 | completed 3/5 | c4dfb2b |
| [hzy-batch-recall-cutoff](../../results/hzy-batch-recall-cutoff/20261222T163906Z-hzy-batch-recall-cutoff-8a1a722b/) | 3 | 5 | completed 3/5 | c4dfb2b |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T163024Z-hzy-ci-shard-affinity-a6202ec4/) | 3 | 1 | completed 5/5 | e6119e3 |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T163143Z-hzy-ci-shard-affinity-1e457fc5/) | 3 | 2 | completed 5/5 | e6119e3 |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T163300Z-hzy-ci-shard-affinity-fea444ef/) | 3 | 3 | completed 5/5 | e6119e3 |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T163354Z-hzy-ci-shard-affinity-a022a69c/) | 3 | 4 | completed 5/5 | e6119e3 |
| [hzy-ci-shard-affinity](../../results/hzy-ci-shard-affinity/20261222T163500Z-hzy-ci-shard-affinity-ecfdde4a/) | 3 | 5 | completed 5/5 | e6119e3 |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T163844Z-hzy-dated-bom-shortages-81ddd4f8/) | 3 | 1 | completed 7/7 | ced5011 |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T164011Z-hzy-dated-bom-shortages-83760df5/) | 3 | 2 | completed 7/7 | ced5011 |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T164215Z-hzy-dated-bom-shortages-52dbc4c0/) | 3 | 3 | completed 7/7 | ced5011 |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T164435Z-hzy-dated-bom-shortages-84ccf5eb/) | 3 | 4 | completed 7/7 | ced5011 |
| [hzy-dated-bom-shortages](../../results/hzy-dated-bom-shortages/20261222T165237Z-hzy-dated-bom-shortages-6fc2104e/) | 3 | 5 | cancelled 1/7 | ced5011 |
| [hzy-regional-policy-publication](../../results/hzy-regional-policy-publication/20261222T163554Z-hzy-regional-policy-publication-54c4672a/) | 2 | 2 | provider_error 1/6 | c4dfb2b |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T163522Z-hzy-stratified-experiment-close-acce6ed3/) | 2 | 1 | completed 5/6 | c4dfb2b |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T163601Z-hzy-stratified-experiment-close-51e9cc35/) | 2 | 2 | completed 5/6 | c4dfb2b |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T163727Z-hzy-stratified-experiment-close-e94d5295/) | 2 | 3 | completed 5/6 | c4dfb2b |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T163757Z-hzy-stratified-experiment-close-5d19d30a/) | 2 | 4 | completed 5/6 | c4dfb2b |
| [hzy-stratified-experiment-close](../../results/hzy-stratified-experiment-close/20261222T163850Z-hzy-stratified-experiment-close-a63b537b/) | 2 | 5 | completed 6/6 | c4dfb2b |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T163024Z-hzy-tiered-meter-close-93bb8814/) | 2 | 1 | completed 2/5 | e6119e3 |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T163200Z-hzy-tiered-meter-close-64d68873/) | 2 | 2 | completed 2/5 | e6119e3 |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T163256Z-hzy-tiered-meter-close-220b3bcd/) | 2 | 3 | completed 2/5 | e6119e3 |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T163359Z-hzy-tiered-meter-close-3b94f461/) | 2 | 4 | completed 2/5 | e6119e3 |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T163504Z-hzy-tiered-meter-close-26203385/) | 2 | 5 | completed 2/5 | e6119e3 |
| [hzy-tiered-meter-close](../../results/hzy-tiered-meter-close/20261222T164428Z-hzy-tiered-meter-close-e8091a13/) | 3 | 2 | provider_error 1/5 | 57dcbb9 |
