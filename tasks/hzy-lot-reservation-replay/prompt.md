# 原子改单与跨库调拨预留重放

## 工作场景与目标

冷库更换预留系统，需要从带更正的流水还原两个历史业务日。批次可以跨站点拆分，订单改动必须作为整体提交，冻结与剩余保质期也会影响能否分配。

## 可用资料

- `inputs/policy.json` 给出报告入库截点 known、观察业务日 days、每 SKU 最短保质天数 minimum。
- `inputs/journal.json` 给出 tick、seq、posted、rev 及载荷 event。载荷前两项是事件 ID 和操作。

## 业务规则和交付

两个观察日各自从空状态重放。同事件 ID 在 `posted <= known` 的行中全量采用最高 rev。对每个观察日，只应用业务日 tick 不大于观察日的该版本，按 tick、seq 升序；各有效事件的键在此顺序上唯一。修订可能把原操作替换成 `void`，该操作无副作用且状态为 `void`。批次按 (站点, 批次号) 记可预留余额及冻结状态，不收回已有预留。未显式冻结的新站点库存初始未冻结。

- `receive, lot, sku, site, expiry, units` 建立批次，记 `received`。
- `hold, site, lot, boolean` 设置冻结，记 `held` 或 `released`。
- `transfer, lot, from, to, units` 仅允许源站点未冻结且余额足够时全量调拨。保留批次名、SKU 和有效期，已有目标批次保持原冻结状态。成功 `transferred`，否则 `transfer_rejected`，不改两地的库存。
- `cancel, order` 取消现有预留并逐站逐批返还原量，不因冻结或临期丢弃。成功 `cancelled`，无现有预留 `not_open`。
- `reserve, order, lines`，每行是 `[SKU,数量,到期日下限,候选站点优先数组]`。如果有旧预留，在临时账本先全量退回；再按行顺序分配。只用对应 SKU、候选站点内、未冻结、有效期不少于 `max(到期日下限,tick+minimum[SKU])` 的批次。依次按到期日、候选站点先后、批次 ID 升序，允许拆分。多行共用临时库存，任何一行缺货则全部回滚，包括原预留，记 `rejected`。成功提交全部新分配，有旧预留记 `replaced`，否则 `reserved`。

输出 `visible_revisions`（全部可见事件到最终版本，含观察日之后）及 `close_day_6`、`close_day_10`。两个快照各有 `event_status`（执行范围内全部事件）、`request_allocations`（每个 reserve 事件到分配映射，失败为 null）、`open_orders`（有效订单到当前分配映射）、`ending_lots`（已创建站点批次到 `{held,free}`，零量也保留，过期与冻结不改变 free）。分配映射统一按 `站点/批次` 聚合件数。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
