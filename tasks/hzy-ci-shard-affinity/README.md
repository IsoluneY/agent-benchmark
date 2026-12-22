# 冷热双工况下的 CI 分片与迁移优化

## 出题动机

发布流水线有 20 套用例、五台异构执行器。同一分配要同时适用于热缓存和冷缓存，容量与隔离限制在两种工况下都必须满足。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `assignments`：共同分配满足缓存、互斥与四级优化
- `worker_seconds`：逐执行器、逐工况去重计启动时间
- `objective`：最坏工况、总时长、迁移量均为最优解对应值

关键反例 `objective`：只从热缓存工况取耗时上界，漏掉冷缓存路径。

## 作者验证

- Revision 2。首轮基线全过，增加冷热双工况、缓存容量和迁移目标以提高区分度。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，5/5](../../results/hzy-ci-shard-affinity/20261222T161203Z-hzy-ci-shard-affinity-bceaf25c/)
  - revision 2，[completed，5/5](../../results/hzy-ci-shard-affinity/20261222T161753Z-hzy-ci-shard-affinity-f28edfef/)
