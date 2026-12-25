# 仓库波次开通与冷链全局成本优化

## 出题动机

仓储大促发运需要在多轮正式修订后的终态规则下联合决策：**开通哪些班次、每单分配到哪个已开通班次或留单**，并在温层容量、创建时间、冻结放行与冷链顺延等硬约束下达到全局整数成本最小。A 基线、N-01/N-02/N-03 部分覆盖链中，N-02 的 B2 线路插队被 N-03 撤销，但 `pre_approved` 冻结放行与冷链独立约束继续有效；三条正式通知各有一处括号换算错误：N-01 把 1 小时误注为 360 秒、N-02 把 30 分钟误注为 180 秒、N-03 把北京时间 18:00 误注为 UTC `12:00:00Z`（正确为 `10:00:00Z`）。题目检验规则合并、时区换算、闭区间边界与全局组合优化能力，逐单贪心、只开最便宜班次或只按局部规则分配都无法达到全局最优。全部输入为原创合成数据，不含真实业务或私人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立算法交叉验证和 `bench.py check` 验证。

## 验收设计

`out/` 仅接受 3 个文件：`waves.csv`、`manifest.json`、`corrections.csv`。评分器不 import 参考解；`optimal_objective` 独立枚举 6 个班次的全部 `2^6` 开通子集，并用自行实现的 Bellman-Ford 最小费用流（含留单罚金弧与分温层容量节点）计算每个子集的最优分配成本，与参考解的 SPFA 最小费用流实现相互独立。

共 7 个检查项：

1. `inputs_preserved`：`workspace/inputs` 文件集合与字节和原题 `inputs/` 完全一致，含 `handoff/`。
2. `deliverable_schema`：`out/` 文件集合精确；`opened_shift_ids` 为升序去重字符串数组；`total_cost_cents/assigned_count/unassigned_count` 为非负严格 JSON int；`shift_usage` 覆盖全部 6 个班次且每项恰含 `shift_id,used_ambient,used_chilled,used_frozen`；CSV 表头合法。
3. `feasibility`：22 个订单各出现一次；只能进入已开通班次；每班每温层不超过对应容量；`ship_ts >= created_ts`；未放行的冻结单必须留单；`temp_zone=chilled` 且 `created_ts >= 2026-12-12T10:00:00Z` 的订单只能进入 `ship_ts >= 2026-12-12T12:00:00Z` 的班次。
4. `cost_recompute`：按 `waves.csv`、开通集合和输入成本重算 `sum(open_cost_cents) + sum(handle_cost_cents) + sum(penalty_cents)`，必须等于 `manifest.json` 的 `total_cost_cents`。
5. `optimal_objective`（`negative_check`）：候选方案重算总成本必须等于独立求解的全局最小值 **142721**；任意满足全部硬约束且成本等于最小值的方案均接受。
6. `fact_corrections`：`corrections.csv` 恰好 3 行，精确值为 `N-01="3600"`、`N-02="1800"`、`N-03="2026-12-12T10:00:00Z"`。
7. `cross_artifact_consistency`：`assigned_count/unassigned_count` 与 `waves.csv` 一致；`shift_usage` 每班每温层用量与 `waves.csv` 加总一致。

参考解得分：**7/7**，最优成本 142721，开通 `SH-04`、`SH-05`，分配 21 单、留单 1 单。反例（`negative.py`，`mode="open_all"`）强制开通全部 6 个班次但在该开通集合下仍做最优分配，方案可行且清单完全自洽，成本 235299，稳定得 **6/7**，仅 `optimal_objective` 失败。

数据边界与反事实断言：

- 22 个订单按温层为 ambient 8、chilled 8、frozen 6；6 个班次容量与开通成本差异显著。
- 最优方案开通 `SH-04`（30,000 分开通费）与 `SH-05`（45,000 分），`SH-04` 三个温层用量恰好打满 5/4/3；留单 `O005` 为未放行冻结单。
- `O011`、`O019` 为 `pre_approved="true"` 的冻结单并成功分配；`O010`、`O011` 的 `created_ts` 恰为 `2026-12-12T10:00:00Z`，7 个冷藏晚到单均受 `ship_ts >= 12:00:00Z` 限制；`O014` 的 `created_ts` 恰等于 `SH-02` 的 `ship_ts`（10:30:00Z），但因属于冷藏晚到单而不得进入 `SH-02`。
- `SH-03` 发车时刻为 `11:59:00Z`，比 `SH-04` 的 `12:00:00Z` 早 1 分钟；仅开通 `SH-03` 并最优分配的成本为 377185，强制全开为 235299，均严格劣于全局最优 142721。参考解与评分器两种独立算法均得到 142721。

格式等价与容错规则：CSV 使用 `utf-8-sig` 与 `csv.reader(strict=True)` 读取，按列名映射，接受行序、列序、BOM 与换行差异，拒绝重复主键/表头、列集合错误、行列宽不符；非负整数列严格匹配 `^\d+$`。JSON 接受 BOM、空白和键顺序差异，拒绝重复键，`strict_equal` 严格区分 `int`/`bool`/`float`。缺文件、缺 `out/`、坏表头、截断 JSON 等异常都在各 check 内捕获并返回退出码 `1` 与合法 checks JSON。

## 作者验证

- `revision`：`2`。
- 在仓库根目录运行 `python -X utf8 bench.py check wave-dispatch-cutoff`：退出码 `0`，`verified: true`，参考解 `7/7`，反例 `6/7`（仅 `optimal_objective` 失败）。stdout 原样保存于 `evaluation/check-evidence.json`。
- 独立算法交叉校验（`/tmp/check_global_opt_algorithms.py`）：参考解 SPFA 最小费用流与评分器 Bellman-Ford 独立求解均得最优值 `142721`，最优开通集合 `SH-04/SH-05`；全开成本 `235299`、仅开 `SH-03` 成本 `377185`，均严格劣于最优。
- 通用自测（`/tmp/selftest_all.py`）：CSV 打乱行序与列序 + BOM + CRLF、JSON 重排键序 + 改缩进 + BOM 后仍 `7/7`；把 `manifest.json` 整数字段改为布尔 `true` 时退出码 `1`、合法单行 JSON；删除交付文件、删除整个 `out/`、错误表头、截断 JSON 四组容错均退出码 `1`（非 `2`）且输出合法 checks JSON。`reference.py` 约 `0.032` 秒、`grade.py` 约 `0.045` 秒，均远低于 5 秒。

## 难度加深与 revision 说明

- `revision` 从 `1` 升至 `2`。rev1 是静态优先级 + 逐单贪心分配，检查项 8 个、交付 4 个文件，强模型按规则顺序扫一遍即可通过。
- rev2 改为全局优化：新增 `order_costs.csv` 完整处理成本矩阵与 `penalty_cents` 留单罚金，`shifts.csv` 含开通成本与分温层容量；必须联合决定开通集合与分配/留单。交付精简为 `waves.csv`、`manifest.json`、`corrections.csv` 3 个文件；检查重组为 7 个，`negative_check` 从 `merge_scope` 改为 `optimal_objective`。贪心与只开便宜班次均严格劣于全局最优。
- 旧 revision 1 真实运行结果目录保留在 [`../../results/wave-dispatch-cutoff/20261225T065914Z-wave-dispatch-cutoff-dc0ab3f9/`](../../results/wave-dispatch-cutoff/20261225T065914Z-wave-dispatch-cutoff-dc0ab3f9/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**7/7**，整题通过 `true`。
- 实际模型请求 `5` 次，工具调用 `4` 次，耗时 `16.592` 秒；开始时间（UTC）`2026-12-25T07:47:21+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `deb99dc014bd3e68f07e47fe5ed6dabd8cbe835780905d4cc562e89036cc9c8a`。
- 共享证据目录：[results/wave-dispatch-cutoff/20261225T074721Z-wave-dispatch-cutoff-e916f52a](../../results/wave-dispatch-cutoff/20261225T074721Z-wave-dispatch-cutoff-e916f52a)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/wave-dispatch-cutoff/20261225T065914Z-wave-dispatch-cutoff-dc0ab3f9`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/wave-dispatch-cutoff/20261225T074721Z-wave-dispatch-cutoff-e916f52a`（题目 revision `2`）：状态 `completed`，评分 `7/7`。
