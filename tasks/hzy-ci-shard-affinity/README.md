# 单点故障重派的 CI 预布置与场景恢复

## 出题动机

CI 的正常分片一旦启动就不能迁移幸存节点上的套件。需要预先规划正常布局，并为任一指定运行节点掉线生成只重派受影响套件的恢复方案。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `normal`：可恢复的最优正常分配和时间
- `recovery`：场景中幸存套件固定、重派最优及耗时
- `objective`：正常方案五级消歧

关键反例 `recovery`：继续把套件交给已故障的执行器。

## 作者验证

- Revision 4。加难为正常预布置及逐个故障场景只重派失联套件。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T163844Z-hzy-ci-shard-affinity-a738e283/)。
- 第 2 轮 [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T163932Z-hzy-ci-shard-affinity-bd11e376/)。
- 第 3 轮 [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164031Z-hzy-ci-shard-affinity-4dc3846d/)。
- 第 4 轮 [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164133Z-hzy-ci-shard-affinity-19ffa320/)。
- 第 5 轮 [completed 5/5](../../results/hzy-ci-shard-affinity/20261222T164233Z-hzy-ci-shard-affinity-87997257/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
