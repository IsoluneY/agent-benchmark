# 工时核算与最小成本补班全局优化

## 出题动机

薪酬核算中最容易出错的是跨零点班次的日期边界、迟到豁免与提前打卡封顶的多轮修订、补卡单与原始打卡的优先级，以及调休抵扣范围和夜班津贴口径变更。本题中 A（15 分钟豁免、22-06 重叠分钟折算夜班津贴）、B（30 分钟豁免、调休抵所有加班）与 C（10 分钟豁免、30 分钟提前上限、调休仅抵 1.5 倍、跨零点固定 5000 分夜班津贴）层层部分覆盖，三条正式通知各藏 1 处括号秒数换算错（N-01 把 15 分钟误注为 150 秒、N-02 把 30 分钟误注为 180 秒、N-03 把 30 分钟误注为 180 秒）。

revision 2 在既有薪酬核算之外新增**最小成本补班全局优化**：6 个缺口必须各选一名候选员工覆盖，同时满足技能、可用性闭区间、周工时上限与 11 小时（660 分钟）休息间隔，最小化 `backfill_total_cost_cents`；逐缺口选最便宜员工会重复占用同一员工并违反周上限/休息约束，必须全局联合求解。全部员工、排班、打卡、候选与缺口均为原创合成数据，不含真实个人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立算法交叉验证和 `bench.py check` 验证。

## 验收设计

`out/` 仅接受 5 个文件：`payroll.csv`、`exceptions.csv`、`backfill_plan.csv`、`summary.json`、`corrections.csv`。评分器不 import 参考解，自行读取原始输入复算薪酬，并用独立分支限界搜索（与参考解的记忆化 DFS 不同）求补班最优值。

共 9 个检查项：

1. `inputs_preserved`：`workspace/inputs` 文件集合与字节和原题 `inputs/` 完全一致（含 `handoff/`）。
2. `fact_corrections`：`corrections.csv` 恰好 3 行、无重复 `ref_id`，精确值为 `N-01="900"`、`N-02="1800"`、`N-03="1800"`（被覆盖通知的括号错误仍须登记）。
3. `payroll_minutes`：`payroll.csv` 覆盖全部 8 名员工且主键唯一；`regular_min/ot15_min/ot20_min/ot30_min/comp_used_min/ot15_bill_min` 与期望一致，`exceptions.csv` 恰好为 2 条 `missing_punch`（`E004/S1007`、`E006/S1012`）。
4. `payroll_pay`：`payroll.csv` 的 `employee_id` 与 `pay_cents` 与期望一致（1/1.5/2/3 倍整数分钟费率公式，且 `pay_cents` 不含夜班津贴）。
5. `night_allowance`：`payroll.csv` 的 `night_allowance_cents` 列与 `summary.json` 的 `total_night_allowance_cents` 与期望一致（仅排班跨本地日期且 `work_min >= 240` 发固定 5000 分）。
6. `backfill_feasibility`：`backfill_plan.csv` 每个缺口恰好一行；员工存在且技能匹配、缺口闭区间完整落在其某条可用区间内；行 `cost_cents = gap_minutes * (hourly_rate_cents // 60)`；员工全部既有排班 `planned_min` 加补班分钟数不超过 `weekly_cap_min`；合并既有排班与补班按开始时间排序后相邻间隔均 `>= 660` 分钟（用排班时间而非打卡时间）。
7. `backfill_optimal_cost`（`negative_check`）：方案可行且计划总成本等于独立分支限界最优值 **115560**，同时 `summary.json` 的 `backfill_total_cost_cents` 与计划成本一致；任意达到全局最小值的可行方案均接受。
8. `summary_totals`：`summary.json` 顶层精确 11 键且全部为严格 JSON int；其中 9 个薪酬汇总键（员工数、异常数、五类分钟、`total_pay_cents`、`total_night_allowance_cents`）与期望严格一致。
9. `cross_artifact_consistency`：`out/` 精确 5 个文件；员工覆盖与异常计数/原因正确；`summary.json` 各项薪酬合计与自身 `payroll.csv` / `exceptions.csv` 一致；每位员工 `ot15_bill_min = ot15_min - comp_used_min` 且 `pay_cents` 可由自身分钟列与输入时薪重算；补班成本仅计入 `backfill_total_cost_cents`，不混入 `total_pay_cents` 或夜班津贴。

参考解得分：**9/9**。最优补班计划成本 **115560**：`G01→E002(12240)`、`G02→E001(12000)`、`G03→E005(7320)`、`G04→E004(7200)`、`G05→E008(52800)`、`G06→E007(24000)`。反例（`negative.py`，`backfill_mode="negative"`）保持全部薪酬、异常、纠错完全正确，仅改用一组可行但非最优的补班方案（成本 **157200**）并同步更新 `summary.json`，内部自洽，稳定得 **8/9**，仅 `backfill_optimal_cost` 失败。

数据边界与反事实断言：

- 迟到正好 10 分钟（`S1001` 08:10 进）豁免，迟到 11 分钟（`S1004` 09:11 进）不豁免；提前 30 分钟（`S1002` 21:30 进 22:00 班）恰好命中上限，提前 20 分钟（`S1003` 07:40 进 08:00 班）完整计入。
- 跨零点夜班：`S1002` 有效出勤 510 分钟、`S1005` 479 分钟发 5000 分；`S1008` 有效出勤恰为 240 分钟（含等号）发 5000 分；同日 `S1006`（21:00–23:59，179 分钟）与 `S1014`（有效 180 分钟）不发。
- 缺卡与补卡：`E004/S1007` 无打卡行、`E006/S1012` 空打卡记异常；`E005/S1009`、`E005/S1010` 由补卡单救回；`E008/S1016` 有两张补卡单，取 `request_id` 字典序最小的 `REQ-600001`（下班 18:00）而非 `REQ-600002`（19:00）。
- 调休只抵 1.5 倍：`E001` 60 抵 10、`E005` 90 抵 25、`E007` 120 抵 45、`E008` 120 抵满 120（余额 800）；`E006` 的 120 分钟节假日 3 倍加班不被抵扣。
- 补班约束：6 个缺口技能分别为 QC/QC/CS/CS/WH/OPS；可用性端点均含等号（如 `E002` 可用止于 10:00 恰覆盖 `G01` 08:00–10:00，`E008` 可用止于 12:00 恰覆盖 `G05` 08:00–12:00）；`E007` 周上限 1200、既有排班 960 分钟，若承担 `G05` 240 分钟恰好打满 1200，且 `G05` 与 `G06` 同在 12-03 相隔仅 120 分钟（`< 660`），休息间隔单独禁止同一员工同时承担二者；逐缺口取最便宜员工（`E001/E004/E007` 重复）会违反周上限与休息约束，不可行；可行反例 157200 严格大于最优 115560。

格式等价与容错规则：CSV 使用 `utf-8-sig` 和 `strict=True` 读取，按列名映射、按主键排序，接受 BOM、列序/行序差异和换行差异，拒绝重复主键、缺列/多列与行列不齐；非负整数列必须匹配 `^\d+$`，拒绝小数、千分位、布尔字样；JSON 用 `object_pairs_hook` 拒绝重复键，`strict_equal` 先比类型再比内容，拒绝布尔/浮点冒充整数。缺文件、删除 `out/`、坏表头、截断 JSON 等异常都在各 check 内捕获并返回退出码 `1` 与合法 checks JSON。

## 作者验证

- `revision`：`2`。
- 在仓库根目录运行 `python -X utf8 bench.py check overtime-roster-audit`：退出码 `0`，`verified: true`，参考解 `9/9`，反例 `8/9`（仅 `backfill_optimal_cost` 失败：`157200 != 115560`）。stdout 原样保存于 `evaluation/check-evidence.json`。
- 独立算法交叉校验（`/tmp/check_global_opt_algorithms.py`）：参考解记忆化 DFS 与评分器独立分支限界均得最优值 `115560`；反例方案通过全部硬约束校验且成本 `157200 > 115560`；逐缺口最便宜贪心方案被证实违反周上限/休息约束。
- 通用自测（`/tmp/selftest_all.py`）：CSV 打乱行序与列序 + BOM + CRLF、JSON 重排键序 + 改缩进 + BOM 后仍 `9/9`；`summary.json` 整数字段改布尔 `true` 时退出码 `1`、合法单行 JSON；删除交付文件、删除整个 `out/`、错误表头、截断 JSON 四组容错均退出码 `1`（非 `2`）且输出合法 checks JSON。`reference.py` 约 `0.017` 秒、`grade.py` 约 `0.019` 秒，均远低于 5 秒。

## 难度加深与 revision 说明

- `revision` 从 `1` 升至 `2`。rev1 只做静态薪酬台账（4 个输出文件、8 个检查项，`negative_check=night_allowance`），强模型按规则写一次脚本即可全过。
- rev2 新增 `gaps.csv`、`candidates.csv`、`availability.csv` 与 6 缺口最小成本补班全局优化，技能/可用性/周上限/休息间隔耦合，逐缺口贪心不可行；交付由 4 个增至 5 个（新增 `backfill_plan.csv`，`summary.json` 扩展为 11 键），检查重组为 9 个，`negative_check` 从 `night_allowance` 改为 `backfill_optimal_cost`。薪酬规则与三处事实纠错机制保持不变。
- 旧 revision 1 真实运行结果目录保留在 [`../../results/overtime-roster-audit/20261225T065915Z-overtime-roster-audit-1245b62b/`](../../results/overtime-roster-audit/20261225T065915Z-overtime-roster-audit-1245b62b/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `4` 次，工具调用 `4` 次，耗时 `27.332` 秒；开始时间（UTC）`2026-12-25T07:47:24+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `0971016b5c78d8a929ddda07ad971ca9c2035eba58e73a88736c996c14f1dc28`。
- 共享证据目录：[results/overtime-roster-audit/20261225T074724Z-overtime-roster-audit-bb3c597d](../../results/overtime-roster-audit/20261225T074724Z-overtime-roster-audit-bb3c597d)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/overtime-roster-audit/20261225T065915Z-overtime-roster-audit-1245b62b`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/overtime-roster-audit/20261225T074724Z-overtime-roster-audit-bb3c597d`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
