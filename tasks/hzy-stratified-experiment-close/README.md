# 集群随机实验的可复算管线结案

## 出题动机

灰度由租户随机分组，用户别名可被重新登记，最终想衡量租户平均提升。交接包应区分污染、洗脱期与观察未满，以及退款后的净转化。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `status`：账号租户对齐与多种排除的优先级
- `enrolled`：首曝、身份修订、净订单归因及封顶
- `cluster_ledger`：按层组租户聚合
- `effects`：租户等权、跨层固定权重及精确结果
- `leave_one_tenant_out`：逐租户影响与空组边界

关键反例 `enrolled`：忽略随访里的退款，把净负值账号计成转化。

## 作者验证

- Revision 3。明确首曝编号类型，并输出逐租户留一敏感性分析。
- 离线验证：`check` 通过，参考解 7/7，关键反例 6/7（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164328Z-hzy-stratified-experiment-close-661180fe/)。
- 第 2 轮 [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164441Z-hzy-stratified-experiment-close-f1961d11/)。
- 第 3 轮 [completed 2/7](../../results/hzy-stratified-experiment-close/20261222T164551Z-hzy-stratified-experiment-close-b5607e49/)，失分 status、enrolled、cluster_ledger、effects、leave_one_tenant_out。
- 第 4 轮 [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164709Z-hzy-stratified-experiment-close-0e47ca02/)。
- 第 5 轮 [completed 7/7](../../results/hzy-stratified-experiment-close/20261222T164757Z-hzy-stratified-experiment-close-70195c00/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
