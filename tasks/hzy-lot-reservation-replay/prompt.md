# 冷库批次预留流水重放

## 工作场景与目标

仓库切换库存系统前需要重放两天以上的原始作业流水。输出供结算团队复核被拒绝的订单、批次选货和期末可用量。

## 可用资料

- `inputs/journal.json` 是乱序事件记录，每行包含逻辑日 `tick`、日内顺序 `seq` 和载荷 `event`。
- `inputs/policy.json` 按 SKU 给出最短剩余保质天数。

## 业务规则和交付

按 `(tick, seq)` 升序重放。载荷前两位是事件 ID 和类型。同 ID 重投只执行并记录第一次。
- `receive, lot, sku, expiry, qty` 新入库，批次初始未冻结，记 `received`。
- `hold, lot, boolean` 改冻结状态，分别记 `held` 或 `released`，不取消既有预留。
- `pick, order, sku, qty, required_expiry` 在同 SKU、未冻结、可用量大于零、且有效期不少于 `max(required_expiry, tick + SKU最短天数)` 的批次里，按有效期、批次 ID 升序分配。允许拆批，必须一次全量满足。无解记 `insufficient`，不扣任何库存；成功记 `picked`。
- `cancel, order` 只撤销一次仍有效的成功预留，逐批返还库存，即使批次已过期或冻结，记 `cancelled`；其他情况记 `no_open_pick`。

交付 `event_status`（事件 ID 到状态），`picks`（每个成功预留订单到 `{active, allocations}`，含后来取消者，`allocations` 为批次 ID 到数量），`ending_lots`（全部批次 ID 到 `{available, held}`，可用量字段是扣减预留后的账面数，不将冻结或过期数置零）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
