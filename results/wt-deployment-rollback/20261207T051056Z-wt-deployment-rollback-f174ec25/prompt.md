# 审计部署事务与完整回滚

## 工作场景与目标

虚构开发团队需要从离线部署记录重建已提交版本，并分清健康检查失败和依赖不满足的事务。仅模拟版本状态，不实际部署软件、启动服务或访问网络。

## 可用资料与规则

- `inputs/services.json` 包含初始 `versions` 和完整的 `dependencies`。
- `inputs/transactions.json` 给出事务及 `seq`；按 `seq` 升序处理。
- 每次先复制上次已提交版本，把该事务 `set` 内的所有版本一次性覆盖到候选状态，随后检查完整依赖图。只检查最终候选，不逐字段检查，也不依赖 `set` 的键顺序。
- 依赖表示：若 `service` 的候选版本不小于 `version_at_least`，则 `requires` 的候选版本必须不小于 `requires_at_least`。也要检查本事务未修改的服务。
- 若 `healthy=false`，整个事务回滚，原因 `health`；否则若有任意依赖不满足，整个事务回滚，原因 `dependency`；其余全部提交。两个原因同时成立时以 `health` 为准。
- 回滚恢复所有服务到该事务开始前已提交状态，不能留下部分修改。

## 完成条件

创建 `out/` 并交付：

1. `out/versions.csv`：UTF-8 CSV，字段 `service,version`，每个服务一行且版本为整数。行和列顺序不影响验收，建议按服务名称排序。
2. `out/audit.json`：一个对象，恰含 `committed` 和 `rolled_back`。`committed` 是按事务 `seq` 顺序的已提交 ID 数组；`rolled_back` 是按 `seq` 顺序的对象数组，每个对象恰含字符串 `id` 和 `reason`，原因只能是 `health` 或 `dependency`。没有对应事件时使用空数组。数组顺序表示实际执行顺序；对象键顺序、缩进不影响验收，JSON 不得有重复键。

不要修改 `inputs/` 中的文件集合或字节内容。只需提交数据产物，不需提交求解脚本。输入为原创合成业务材料，不代表真实部署环境。
