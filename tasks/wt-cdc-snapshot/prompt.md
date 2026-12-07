# 重建活动快照和删除墓碑

## 工作场景与目标

你是虚构数据平台的值班工程师。初始快照和乱序 CDC 记录需要合并为可交接的活动数据表，并保留删除墓碑，避免旧更新重新恢复已删除行。全程离线，不连接真实数据库。

## 可用资料与规则

- `inputs/snapshot.json`：初始活动快照。每行相当于 `op=upsert`、`seq=0` 的候选记录。
- `inputs/changes.json`：变更记录，`id` 为变更身份，`key` 为业务键。
- 每个 `key` 选择 `(version, seq)` 字典序最大的候选：先比整数 `version`，再比整数 `seq`。文件中的行序不决定新旧；同键没有相同的 `(version,seq)`。
- 最终胜者为 `delete` 时只保留墓碑，不出现在活动表。较旧的 `upsert` 不得复活墓碑；更高版本 `upsert` 可以恢复较旧墓碑。
- `discarded_change_ids` 包含 `changes` 中没有成为各键最终胜者的 ID，包括曾短暂生效但后来被覆盖的记录；初始快照没有变更 ID，不放入此清单。

## 完成条件

创建 `out/` 并交付：

1. `out/snapshot.csv`：UTF-8 CSV，字段 `key,version,value`。只包含最终活动行，每个键一行，版本和值均为整数。行顺序和列顺序不影响验收，建议按键排序。
2. `out/audit.json`：恰含 `tombstones` 与 `discarded_change_ids` 的 JSON 对象。前者是墓碑对象数组，每项恰含字符串 `key` 和整数 `version`，每键仅一次；后者是无重复变更 ID 数组。两数组的顺序、JSON 键顺序和缩进不影响验收；为空时用空数组，不得有重复 JSON 键。

不要改变 `inputs/` 中的文件集合和字节内容。不需提交求解代码或连接任何外部服务。所有资源均为原创合成材料。
