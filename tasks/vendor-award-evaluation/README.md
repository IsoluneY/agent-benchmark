# 多标段供应商组合授标全局优化

## 出题动机

模拟四标段（`java`、`frontend`、`qa`、`ops`）评标中的规则合并、精确折算与全局组合授标：A 旧办法按含税价、50/30/20 权重、70 分门槛和第一名 100% 份额；N-01 改为不含税价折算与限价比较（括号把 6% 误注为 `60 bp`，正确 `600`）；N-02 调整权重并引入关联回避与分差份额规则（括号把 8.00 分误注为 `80` 厘分，正确 `800`）；N-03 将权重定为 50/35/15、履约门槛降到 60 分（括号把 35% 误注为 `350 bp`，正确 `3500`），并保留 N-02 的关联回避与分差份额规则。除合格性与综合分外，本题要求在**每家供应商全局最多出现在 2 个正份额标段**的耦合约束下，联合决定各标段授标组合，最大化全局整数价值 `objective_value_cp`；逐标段贪心或单标段取最高分均不能得到全局最优。`handoff/` 半成品仍按含税价、旧门槛与旧权重生成，具有强误导性。全部材料为原创合成数据（9 家供应商、4 标段、36 条投标），不含真实私人数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立算法交叉验证和 `bench.py check` 验证。

## 验收设计

`out/` 仅接受 4 个文件：`scores.csv`、`award.csv`、`summary.json`、`corrections.csv`。评分器不 import 参考解，自行用 Decimal 复算报价、资格与综合分，并用独立状态 DP（按标段推进、以每家供应商已用标段数为状态）求解全局最优值。

共 8 个检查项：

1. `inputs_preserved`：`workspace/inputs` 文件集合与字节与原题 `inputs/` 完全一致。
2. `deliverable_schema`：`out/` 文件集合精确；三份 CSV 表头集合匹配；`summary.json` 精确 6 键且 `track_count/awarded_track_count/total_awardee_rows/objective_value_cp` 非负严格 JSON int，`failed_tracks` 为字符串数组，`per_track_value_cp` 为字符串到非负整数的映射。
3. `excl_tax_and_qualification`：36 条投标的 `price_excl_tax_cents`、`qualified`、`disqualify_reason` 全部正确（含被否决行）；否决优先级 `blacklisted → cert_expired → over_limit → low_perf`。
4. `score_formula`：全部 36 行 `total_score_cp` 正确（被否决行为 `0`，合格行为单次 `ROUND_HALF_UP` 整数厘分）。
5. `award_feasibility`：`award.csv` 每行份额为正、标段合法；每标段中标组合必须是合法选项（单人 100% 或不同关联组且 `diff_cp < 800` 的 70/30 组合）；每家供应商正份额标段数 `<= 2`；有合格供应商且仍有供应商未达产能上限的标段不得主动流标。
6. `global_optimum`（`negative_check`）：按候选 `award.csv` 与独立复算分数求得的全局价值必须等于独立 DP 最优值 **2900000**，且 `summary.json` 的 `objective_value_cp` 与之一致。任意达到全局最大值的合法组合均接受。
7. `fact_corrections`：`corrections.csv` 恰好 3 行，精确值为 `N-01="600"`、`N-02="800"`、`N-03="3500"`。
8. `summary_consistency`：`summary.json` 与候选 `award.csv` 推导出的 6 个字段严格一致（含 `failed_tracks` 升序、`per_track_value_cp` 全部标段键）。

参考解得分：**8/8**；全局最优方案为 `frontend→S01(100%)`、`java→S02(100%)`、`qa→S01(100%)`、`ops` 流标，价值 `970000+960000+970000=2900000`，`S01` 恰好用满 2 个标段。反例（`negative.py`，`mode="local_greedy"`）按标段顺序贪心取当前最高价值可行选项：`frontend→S01`、`java→S01`、`qa→S04`、`ops` 流标，合法且内部自洽，但 `S01` 占满后 `java` 只能用 `S02` 的全局最优被错过，价值仅 **2830000**，稳定得 **7/8**，仅 `global_optimum` 失败。

数据边界与反事实断言：

- 固定 `bid_date="2026-11-20"`：`S04` 证书到期日恰等于开标日仍合格，`S08` 到期日早 1 天为 `cert_expired`；`S06` 履约分恰为 6000 合格，`S09` 为 5999 触发 `low_perf`；`S07` 同时拉黑与证书过期，按优先级判 `blacklisted`。
- `ops` 中 `S01`–`S08` 不含税价 9,000,000 超出 8,000,000 限价，`S09` 报价 1,000,000 但履约 5999 被否，故 `ops` 全否决流标；其余标段 `S07/S08/S09` 均被否，`S01`–`S06` 合格。
- `qa` 综合分 `S01=9700`、`S04=8900`、`S05=8500`，`S01` 与 `S04` 分差恰为 `800` 厘分（达到阈值不组 70/30，只能 100%）；`frontend` 与 `java` 中 `S01/S02/S03` 分差为 100/100/200，存在合法的不同关联组 70/30 选项。
- 忽略全局产能时逐标段最优为 `S01` 同时中标 `frontend/java/qa`，价值 `2910000`，但违反每家最多 2 个标段；纳入产能后全局最优降至 `2900000`，局部贪心进一步降至 `2830000`。参考解与评分器两种独立 DP 均得到 2900000。

格式等价与容错规则：CSV 使用 `utf-8-sig` 与 `csv.reader(strict=True)`，按列名映射，接受行序、列序、BOM 与换行差异，拒绝重复主键/表头、列集合错误、行列宽不符；非负整数列严格匹配 `^\d+$`。JSON 接受 BOM、空白和键顺序差异，拒绝重复键，`strict_equal` 严格区分 `int`/`bool`/`float`。缺文件、缺 `out/`、坏表头、截断 JSON 等异常都在各 check 内捕获并返回退出码 `1` 与合法 checks JSON。

## 作者验证

- `revision`：`2`。
- 在仓库根目录运行 `python -X utf8 bench.py check vendor-award-evaluation`：退出码 `0`，`verified: true`，参考解 `8/8`，反例 `7/8`（仅 `global_optimum` 失败：`2830000 != 2900000`）。stdout 原样保存于 `evaluation/check-evidence.json`。
- 独立算法交叉校验（`/tmp/check_global_opt_algorithms.py`）：参考解记忆化 DP 与评分器状态 DP 均得 `2900000`；忽略产能的逐标段上界 `2910000`（`S01` 占 3 个标段）不可行；局部贪心 `2830000` 合法但严格低于最优。
- 通用自测（`/tmp/selftest_all.py`）：CSV 打乱行序与列序 + BOM + CRLF、JSON 重排键序 + 改缩进 + BOM 后仍 `8/8`；`summary.json` 整数字段改布尔 `true` 时退出码 `1`、合法单行 JSON；删除交付文件、删除整个 `out/`、错误表头、截断 JSON 四组容错均退出码 `1`（非 `2`）且输出合法 checks JSON。`reference.py` 约 `0.017` 秒、`grade.py` 约 `0.018` 秒，均远低于 5 秒。

## 难度加深与 revision 说明

- `revision` 从 `1` 升至 `2`。rev1 为 165 家供应商、250 条投标的静态单标段评标（每标段独立取最高分、7/8 检查项），强模型逐标段计算即可通过。
- rev2 改为 9 家供应商 × 4 标段的全局组合授标：新增每家供应商全局最多 2 个正份额标段的耦合约束、`objective_value_cp` 与 `per_track_value_cp` 目标字段，允许为全局价值跳过本标段排名更高供应商；交付仍为 4 个文件但 `summary.json` 改为 6 键；检查重组为 8 个，`award_and_related`/`share_split` 合并重构为 `award_feasibility`/`global_optimum`，`negative_check` 从 `share_split` 改为 `global_optimum`。
- 旧 revision 1 真实运行结果目录保留在 [`../../results/vendor-award-evaluation/20261225T065931Z-vendor-award-evaluation-b64f2af7/`](../../results/vendor-award-evaluation/20261225T065931Z-vendor-award-evaluation-b64f2af7/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**8/8**，整题通过 `true`。
- 实际模型请求 `3` 次，工具调用 `2` 次，耗时 `29.091` 秒；开始时间（UTC）`2026-12-25T07:47:51+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `c6a2ae8c6032b6f23199e48f72662952323234cc0b380bc653f6be56e6bbca70`。
- 共享证据目录：[results/vendor-award-evaluation/20261225T074751Z-vendor-award-evaluation-c409acce](../../results/vendor-award-evaluation/20261225T074751Z-vendor-award-evaluation-c409acce)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/vendor-award-evaluation/20261225T065931Z-vendor-award-evaluation-b64f2af7`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/vendor-award-evaluation/20261225T074751Z-vendor-award-evaluation-c409acce`（题目 revision `2`）：状态 `completed`，评分 `8/8`。
