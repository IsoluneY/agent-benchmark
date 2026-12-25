# SaaS 月度收入桥接报表核对（arr-bridge-reconciliation）

## 出题动机

SaaS 月度 MRR 桥接报表需要将多期政策修订合并成一套精确口径，常见陷阱包括：主体合并映射的生效月份与多条历史映射覆盖、UTC 自然月与 UTC+8 月份跨零点错位、外币含税金额先折人民币再扣 6% 增值税的次序、`reactivate` 与超期 `trial_to_paid` 计入 `winback` 的恢复（推翻 B 的并入 `new`）、45 天间隔“严格大于”边界、以及集团内部 `cancel` 与 `new` 互抵且 `winback` 不参与互抵。三道正式通知 `N-01`、`N-02`、`N-03` 各含 1 处括号换算注解错误（6% 误注 60 bp、7.20 误注 720 bp、45 天误注 388800 秒），半成品则按 B 旧口径且错用月末汇率。本题检验 Agent 的多源规则部分覆盖、客观换算自纠正、时区/单位边界与多表勾稽能力。全部输入与 IM 记录均为原创合成数据，不含真实私人数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`task.json` 的 `negative_check` 为 `category_bridge`。`grade.py` 共 7 个 check（各自独立 `try/except Exception`，不 import `reference`，不执行候选脚本）：

1. `inputs_preserved`：`workspace/inputs` 与原题目录 `inputs/` 文件集合与字节完全一致。
2. `fact_corrections`：`corrections.csv` 恰好 3 行、`ref_id` 无重复且恰为 `{"N-01","N-02","N-03"}`、`corrected_value` 精确等于 `"600"`、`"72000"`、`"3888000"` 且符合无正号无前导零整数格式。同时纳入规定 `out/` 文件集合检查。
3. `category_bridge`（`negative_check`）：`bridge.csv` 按 `category` 排序后恰为 `opening,new,winback,expansion,contraction,churn,closing` 7 行，`amount_cents` 与期望逐类一致。
4. `group_classification`：`group_bridge.csv` 中 `group_id, new_cents, winback_cents, expansion_cents` 与期望一致，检验主体映射（含生效月未到、同 source 多条映射取最新）、UTC 月份过滤、月均汇率折算与扣税顺序、`trial_to_paid` 严格 45 天边界及 `winback` 单列。
5. `group_offsets_closing`：`group_bridge.csv` 中 `group_id, opening_mrr_cents, contraction_cents, churn_cents, closing_mrr_cents` 与期望一致，检验期初并集口径（未在 `opening.csv` 出现的集团期初为 0）、集团内部互抵后 `churn` 与期末 MRR。
6. `summary_json`：`summary.json` 与期望 `strict_equal`（类型严格，`True`/`1`/`1.0` 互不等同），拒绝重复 JSON 键。
7. `cross_artifact_consistency`：`out/` 下条目集合恰为 4 个规定文件；`bridge.csv` 各类别等于 `group_bridge.csv` 对应列之和；每个集团满足 `closing = opening + new + winback + expansion - contraction - churn`；`summary.json` 的 `group_count`、`closing_mrr_cents`、`net_change_cents` 与集团/类别表自洽且类型严格，并与期望汇总一致。

边界真实触发（生成与独立验证脚本已断言）：恰好 `3888000` 秒与 `3888001` 秒（及 `3887999` 秒）的 `trial_to_paid` 事件；`2026-11-01T00:00:00Z`、`2026-11-30T23:59:59Z`（UTC 月首尾）、`2026-11-30T16:00:00Z`（UTC+8 已是 12 月但 UTC 仍 11 月）与 `2026-10-31T16:00:00Z`（UTC+8 已 11 月但 UTC 仍 10 月）事件；`OLD01` 两条映射取最新生效行、`OLD04` 映射 `2026-12` 才生效故 11 月保留旧 ID 且期初为 0；集团级 `churn_total > new_total`、`churn_total < new_total` 与两者精确相等三种互抵边界。

格式等价与容错规则：
- CSV 用 `utf-8-sig` 与 `csv.reader(..., strict=True)`，按列名映射（列顺序不限），行顺序不限（按主键排序），拒绝重复表头/主键、列名集合不符、行宽不符。整数列按 `^[+-]?\d+$` 接受（允许前导零，拒绝小数点/千分位/布尔字样）；`corrected_value` 精确匹配期望字符串。
- JSON 接受任意空白、缩进、键序与 BOM；`strict_equal` 先判 `type` 再递归比较，严格区分布尔与整数、整数与浮点，`object_pairs_hook` 拒绝重复键。
- 所有文件缺失、`out/` 缺失、表头错误、JSON 损坏或多余文件/目录等异常均在各 check 内部捕获，输出单行 `{"passed": false, "checks": [...]}` JSON 并以退出码 `1` 结束，绝不抛未捕获异常或退出码 `2`。

## 作者验证

- `revision`: `1`。
- 在仓库根目录运行 `python -X utf8 bench.py check arr-bridge-reconciliation`：退出码 `0`，`verified: true`，参考解 `7/7`，反例 `4/7`；stdout 原样保存在 `evaluation/check-evidence.json`。
- 反例（`solve(workspace, obsolete_b_rules=True)` 按 B 旧规则把 winback 与所有 trial_to_paid 并入 new 且不做内部对冲，保持 `corrections.csv` 正确且内部勾稽自洽）实际失败的 check IDs：`category_bridge`（`negative_check`）、`group_classification`、`group_offsets_closing`。由于互抵不改变期末 `closing` 且合并 winback 也不改变总变动，`summary_json` 与内部自洽项保持通过，体现了检查项的区分度。
- `/tmp/test_arr-bridge-reconciliation.py` 独立自测（未留在任务目录）全部通过：
  - 格式等价：CSV 行序与列序打乱、加 UTF-8 BOM、整数列加前导零、JSON 改缩进/键序并加 BOM 后 `grade.py` 退出码 `0` 全过。
  - 类型严格：`summary.json` 整数字段改布尔或浮点、重复 JSON 键、CSV 整数列写 `"120.0"`/`"1,200"`/`"true"` 或重复主键均返回退出码 `1`。
  - 敏感性：5 处独立数值/结构篡改每次均退出码 `1` 且 stdout 为单行合法 JSON。
  - 容错性：删单文件、删整个 `out/`、表头错、JSON 半截、多余文件、多余子目录、乱码 CSV、修改 `inputs/` 共 8 种场景全部退出码 `1`（非 2），`inputs_preserved` 准确捕获输入改动。
  - 边界敏感性：将间隔判定改为 `>=`（宽松边界）会翻转恰好 `3888000` 秒事件从而改变 `bridge.csv`；把阈值换成括号错值、税率换成错值、或改用 `eom_rate` 也均改变输出。
  - 性能：`reference.py` 单次实测约 `0.018` 秒，`grade.py` 单次约 `0.015` 秒，均远小于 5 秒。

<!-- LIVE_RESULTS -->
