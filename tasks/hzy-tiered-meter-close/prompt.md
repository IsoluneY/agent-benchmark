# 共享阶梯池迁移后的双快照账单重算

## 工作场景与目标

多个客户共享日阶梯池。预关账后收到更正计量和追溯归属关系，结算需要重算每笔计费、池内分币和抵扣，以及从预账单到正式账单的调整额。

## 可用资料

- `inputs/close.json`：两个入账截点、本地结算及峰时小时区间（均左闭右开）、各池日基础用量、上一当地日可结转的额度上限 carry_limit 及账单抵扣分。
- `inputs/plans.json`：各账户时差切换参数及毫分（千分之一分）报价。
- `inputs/meter.json`：`[event_id,revision,arrival,account,utc_hour,units,state]`。
- `inputs/membership.json`：`[account,pool,utc_lo,utc_hi,posted,revision]`。

## 业务规则和交付

分别计算 preclose 和 final。计量事件先在 arrival 不大于截点的行里取最高版本，保留版本清单。同一笔事件池归属取账户相同、`utc_lo <= utc_hour < utc_hi`、posted 不大于截点者，先比 posted 大、再 revision 大、再 pool 名小。无匹配以账户名作为专用池。本地小时为 UTC 小时加账户时差；UTC 严格小于账户 switch_at 时取 offset，否则取 after_offset，含恰好切换。结算范围外不计价。本地日是本地小时整除 24，当地钟表小时是本地小时对 24 取余（0–23）。

基础额度由同一池且**本地日号相同**的所有账户共享，先按 UTC 小时再按事件 ID 升序占用；跨账户无需对齐其时区日界。池日初额度等于池日基础量加结转；只有上一个连续当地日同池存在结算行才结转，取其期末剩余额度和 carry_limit 的较小值。有零价作废行也算存在结算行，缺日则下个池日恢复基础额度；每日记录实际结转 carry、日初额度 allowance、期末剩余 remaining。作废记录保留零价结算行且不用额度。额度内外分别用事件账户的低档和高档价格，峰时在每天重复：当地钟表小时 local_hour mod 24 落在峰时区间（左闭右开）时，对全部有效用量加该账户峰时费。例如 37 表示第 1 日 13 点，应按 13 比较峰时区间。不要对单笔事件或单账户先舍入。

每个快照逐池、逐账户汇总毫分，池合计四舍五入为分。先给每账户其毫分向下取整的分，差额分按各账户的毫分余数降序、账户名升序，一户最多再分 1 分。随后该池固定抵扣按各账户分摊分降序、账户名升序，先抵清一个账户再抵下一账户，不能抵成负值，剩余抵扣单列。至少有一个结算行才列出该池；账户即使应缴零也留在池内。

输出 `preclose`、`final`：每一快照有 `visible_revisions`（事件到版本），`events`（结算事件到 `{revision,pool,local_day,base_units,overflow_units,surcharge,charge}`，后两项为毫分），`pools`（池到 `{precredit_cents,payable_cents,unallocated_credit,subtotal_millicents}`，前两项是账户到分，后两项是整数），以及 `tier_ledger`（池到观察到的本地日号字符串到 `{allowance,carry,remaining}`）。第三个顶层字段 `payable_delta` 以池到每个出现在任一快照的账户到 final 减 preclose 的应缴分表示，缺项视零且保留差额为零的条目。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
