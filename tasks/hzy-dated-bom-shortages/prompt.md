# 多快照工厂级配方覆盖与缺料清单

## 工作场景与目标

缺料日报要从通用配方迁移到工厂级配置。历史快照只能看到当时登记的配方和库存，还要区分工厂停用展开与回退到全局配方。

## 可用资料

- `inputs/schema.sql` 定义数据库表。
- `inputs/example.json` 是一组可用于自测的数据，各键是表名，列表内每行按建表字段顺序排列。

## 完成条件

保持 `inputs/` 原样。交付 `out/query.sql`，UTF-8 编码，一条 SQLite 只读查询，可使用普通或递归 CTE，无需加载扩展。验收会将多组不同数据分别装入同一 schema 并执行同一条查询。输出列按以下顺序命名：`snapshot`, `plant`, `sku`, `required`, `free`, `short`, `origins`。行顺序不限，不输出重复行或额外列。

每个 `closes` 行单独计算，订单要求 `orders.seen <= known` 且 `orders.day < until_day`。展开整棵树始终使用同一原始订单的工厂和 day。对每个节点，在相同 parent、scope 为工厂或星号、`lo <= day < hi`、`posted <= known` 的 header 里选一个。工厂专属优于星号，其后选 priority 最大，再选 posted 最大，再选 recipe 字典序最小。

无 header 时为叶；选中 `opaque` 时该节点也是叶，不能使用该版本陈旧明细，不能回退。选中 `released` 时使用该 recipe 的全部 lines，每一行分别展开（component 可重复，line 是内部明细键），子需求为 `max(minimum, ceil(父需求 * numerator / denominator))`。同叶经多条路径到达，每次都累加，不能合并中间需求后统一取整。有效图无环，released 保证有明细。数量为正，比例分子分母为正，计算均在 SQLite 的整数范围。

对每个有叶子需求的 `snapshot,plant,sku` 输出总需求 required、同工厂同 SKU 且 `expiry >= need_expiry`、`posted <= known`、`phase='free'` 的余额之和 free（无则 0）、差额下限为零的 short，以及贡献需求的不同订单 ID 数 origins。不得用其他工厂库存或中间件库存提前冲抵。
