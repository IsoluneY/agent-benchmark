# 双截点与配方更正下的多级拼批召回

## 工作场景与目标

质控要回溯一个既定业务日的流出库存，按报告生成时能看到的最新配方和质检结果推断需复检的批次。不同收货站点有不同阈值。

## 可用资料

- `inputs/notice.json`：业务库存日 `stock_day`、知识截点 `known_at`、受跟踪的批次和站点阈值（万分数）。
- `inputs/assays.json`：原料质检，格式为 `[lot, revision, recorded, signal_bp]`，最新的零值可解除历史信号。
- `inputs/formulas.json`：完整成批配方版本，`[lot, revision, recorded, {组成批次:质量权重}]`；成批关系无环。
- `inputs/flow.json`：`[business_day, seq, recorded, op, shipment_id, site, {批次:件数}]`。退货 site 留空，以原发货站点为准。

## 业务规则和交付

质检和配方各按批次，在 `recorded <= known_at` 的记录中取最高 revision；配方更正是完整替换。没有配方的批次为原料，信号比例是所选质检的 `signal_bp / 10000`，无质检为零。一个成批记录的各原料贡献，是各组成批次相应贡献按组成质量加权平均的结果；经多条路径到达同源要相加，绝不把同一原料贡献覆盖掉。只在输出时写为最简有理数。

库存出入只取 `business_day <= stock_day` 且 `recorded <= known_at`，按业务日及 seq 顺序应用；可见退货逐行扣减原单，不能抵别的单。业务日和记录日为题目虚构序号。批次在某站点的总信号比例按全部原料贡献求和，当总比例乘以 10000 **等于或超过**该站点阈值时，召回该单该批次的全部未退回件数。不可将信号比例乘到应收回件数上。未达到阈值和净零行均省略。

输出 `formula_revisions`（每个可见成品批次到配方版本）；`source_mix`（每个跟踪批次到 `{原料批次:[分子,正分母]}`，省略零贡献，保留空对象）；`site_notices`（有召回件数的站点到 `{"发货ID/批次ID":件数}`）；`outstanding_units`（有召回件数的批次到跨站点汇总数）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
