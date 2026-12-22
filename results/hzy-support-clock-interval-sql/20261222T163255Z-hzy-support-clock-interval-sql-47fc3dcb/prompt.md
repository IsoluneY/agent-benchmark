# 可追溯的加权营业时钟及超线首分钟

## 工作场景与目标

支持团队要用可复用查询核算多次报表快照。营业日历可以关停和重开，暂停和恢复可重叠，工单逾期按服务倍率累计。必须返回首次超线的实际分钟。

## 可用资料

- `inputs/schema.sql` 定义数据库表。
- `inputs/example.json` 是一组可用于自测的数据，各键是表名，列表内每行按建表字段顺序排列。

## 完成条件

保持 `inputs/` 原样。交付 `out/query.sql`，UTF-8 编码，一条 SQLite 只读查询，可使用普通或递归 CTE，无需加载扩展。验收会将多组不同数据分别装入同一 schema 并执行同一条查询。输出列按以下顺序命名：`snapshot`, `ticket`, `business`, `paused`, `charge_units`, `over_units`, `escalation_minute`。行顺序不限，不输出重复行或额外列。

每一 snapshot 独立且含两种时间：done 给观察期截点，known 给登记记录的知识截点。对每张 `opened < done` 的工单，观察期 `[opened,min(closed,done))`，NULL closed 取 done。可为空。以下区间一律左闭右开，分钟边界为整数。

每个观察分钟取相同 queue 且 `published <= known` 的日历覆盖，按 rank 大、published 大、id 小选唯一赢家，无赢家或状态 closed 时不营业。open 的 rate 为每个营业分钟产生的正整数单位。暂停记录先以 `posted <= known` 过滤，再按 (ticket,id) 取 rev 最高的整行。大时点下记录可被撤销或换 interval，`void` 不参与覆盖。NULL hi 表示直到观察期结束。对每个营业分钟从覆盖的非 void 信号按 strength 大、同 strength 下 resume 优于 pause、再 id 小选择赢家。赢家为 pause 才暂停，无信号或 resume 均按日历 rate 计费。

business 是开门分钟，paused 是开门且被暂停分钟，charge_units 是开门未暂停分钟的 rate 之和，over_units 为该和减 budget，最小为零。escalation_minute 是按时间累计账量后首次**严格超出** budget 的分钟起点，恰好达到预算不算超出，无超出为 NULL。出观察域的工单不输出，营业或计费为零时仍输出观察域内工单。数据可能跨数千万分钟，应使用端点和区间而非逐分钟枚举。
