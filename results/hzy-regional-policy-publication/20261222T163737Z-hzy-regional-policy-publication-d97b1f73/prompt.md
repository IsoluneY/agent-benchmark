# 多层地域继承下的双时态条款发布查询

## 工作场景与目标

帮助中心要为多个层级的区域和不同签发快照生成条款时间表。最终文案旁必须保留来源编号与修订，审批撤回和缺文档的审计语义不同。

## 可用资料

- `inputs/schema.sql` 定义数据库表。
- `inputs/example.json` 是一组可用于自测的数据，各键是表名，列表内每行按建表字段顺序排列。

## 完成条件

保持 `inputs/` 原样。交付 `out/query.sql`，UTF-8 编码，一条 SQLite 只读查询，可使用普通或递归 CTE，无需加载扩展。验收会将多组不同数据分别装入同一 schema 并执行同一条查询。输出列按以下顺序命名：`edition`, `region`, `clause`, `lo`, `hi`, `wording`, `source`, `source_rev`, `mode`。行顺序不限，不输出重复行或额外列。

除列出所有地区外，还要给每个快照、每个地区、每个条款完整覆盖快照的 [day_lo,day_hi)。 `regions.parent` 是可空父区域，树无环，适用范围为自己及任意层祖先。发布记录首先按快照 known 截点取 `known_at <= known` 的最高 rev（按全局唯一 record 分组），整行替换。最新 action 为 cancel 时不参与覆盖，不回用旧修订；`publish` 和 `withdraw` 才是签发候选。候选还需要条款相同、scope 属于区域的祖先链且日期落在记录的 [day_lo,day_hi)。

一天内按职责 rank 大、scope 与区域距离小、known_at 大、record 字典序小排序取第一。发布行 mode 为 publish 且携带 wording；撤回行 mode 为 withdraw、wording 为 NULL、仍保留赢家 source（record）与 source_rev；无记录时 mode 为 missing，wording、source、source_rev 均 NULL。相邻天只有 mode、来源、来源修订、文案都相同时才合并，必须输出最大合并段。日期未知或已撤换的旧记录不应创造额外分段。
