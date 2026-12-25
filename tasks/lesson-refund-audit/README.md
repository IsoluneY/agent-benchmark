# 教培消课台账重建与退费清算（lesson-refund-audit）

## 出题动机

教培消课与退费涉及多版本教务规则叠加与精细边界：打卡去重（先 `teacher_signed=="true"`，再最早 `checkin_time`，再 `checkin_id` 字典序，且未签退胜出记录扣 0）、临时请假与提前分钟开闭边界、病假凭证豁免（含空白凭证处理）、A→B→C 的扣课池顺序反复（先买后赠 → 先赠后买 → 恢复先买后赠）与时间序逐条消耗购买/赠送池、服务费元转分与按购买半课时摊分单价、以及 80% 严格超过才收违约金的整数交叉相乘判定与 `approved`/`pending` 分表。三份正式通知 `N-01`、`N-02`、`N-03` 分别含 `1 元=10 分`、`5%=50 bp`、4 小时=`120 分钟` 的括号换算错误，半成品则按先赠后买、病假也扣和错误去重生成。全部学员与打卡记录均为原创合成数据，无真实私人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`task.json` 的 `negative_check` 为 `sick_leave_exemption`。`grade.py` 共 8 个 check（独立 `try/except Exception` 包裹，不 import `reference`，不执行候选脚本）：

1. `inputs_preserved`：`workspace/inputs` 文件集合与字节和原 `inputs/` 完全一致。
2. `fact_corrections`：`corrections.csv` 恰好 3 行、`ref_id` 集合恰为 `{"N-01","N-02","N-03"}` 且无重复，`corrected_value` 精确等于 `"100"`、`"500"`、`"240"` 且无前导零/正号。同时纳入规定 `out/` 文件集合。
3. `consumption_usage`：`consumption.csv` 的 `student_id, purchased_total_half, used_purchased_half, used_gift_half, remaining_purchased_half, remaining_gift_half` 与期望一致（检验去重、`normal`/`trial` 扣减、先买后赠及按时间序消耗两个池）。
4. `sick_leave_exemption`（`negative_check`）：独立筛出输入中所有含病假记录（`leave_type=="sick"`）的学员集合（共 53 人，夹具断言不少于 10 人），校验其 `consumption.csv` 中 `student_id, leave_deduct_half` 与期望一致，独立检验病假豁免与凭证 `strip()` 判空规则。
5. `refunds_approved`：`refunds_approved.csv` 全部 4 列与期望一致（检验仅 approved 入选、单价元转分与 `ROUND_HALF_UP`、80% 严格超过违约金触发与计算）。
6. `refunds_pending`：`refunds_pending.csv` 全部 4 列与期望一致（检验 pending 单独列示并按同一公式预估）。
7. `summary_json`：`summary.json` 与期望 `strict_equal`（严格类型、精确键集合），拒绝重复 JSON 键。
8. `cross_artifact_consistency`：`out/` 下条目集合恰为 5 个规定文件；`consumption.csv` 剩余池与总池/已耗自洽且非负；`refunds_approved.csv`/`refunds_pending.csv` 学员集合分别精确对应 `refunds.csv` 的 `approved`/`pending`；用候选自身 `consumption.csv` 与原始价格输入按退费公式重算，候选的 `refund_before_penalty_cents`、`penalty_cents`、`refund_cents` 必须自洽；`summary.json` 计数与合计（仅 approved 口径）与 approved 表一致且符合期望。

边界真实触发（已在生成与独立验证脚本中断言）：
- `leave_advance_min` 为 `120`、`180`、`239`、`240` 的有效胜出请假记录全部存在；把阈值错用 120 分钟会改变 38 名学员的 `leave_deduct_half`，把 `>=` 改成 `>` 会翻转恰好 240 分钟样本。
- 学员 `S001` 购买 `50` 半单位、恰好消耗 `40` 半单位（`40*5 == 50*4` 恰好 80%），且其唯一可扣请假均为豁免或 `>=240` 分钟使 `leave_deduct_half == 0`，`S001` 在 `refunds_approved.csv` 中 `penalty_cents == 0`；把触发条件改成 `>=` 时 `S001` 立即产生非零违约金。`S003`（`41/50` 超过 80%）在 approved 表触发违约金，`S035` 在 pending 表触发预估违约金。
- 病假豁免边界：含 `proof_no` 纯空白 `"   "`（不豁免）、带前后空格但非空 `" MR-888 "`（豁免）、`leave_type=="normal"` 带凭证号（不豁免）的样本。去重边界：早时间未签退晚时间已签退（后者胜出）、两条已签退不同请假分钟（取最早）、完全相同 `checkin_time` 用 `checkin_id` 字典序打破（`CHK-TIE-A` 胜 `CHK-TIE-Z`）、全部未签退组（扣 0）、试听 `trial`（扣 0）。

格式等价与容错规则：
- CSV 用 `encoding="utf-8-sig"` 与 `csv.reader(..., strict=True)`，按列名映射（列顺序不限），按主键 `student_id`/`ref_id` 排序（行顺序不限），拒绝重复主键、重复表头、错误列集合或行宽不符。整数列按 `^[+-]?\d+$` 转 `int` 比对（接受前导零，拒绝小数点、千分位与布尔字样）；`corrected_value` 精确字符串匹配。
- JSON 允许任意空白、键顺序、缩进与 BOM；`strict_equal` 递归先判 `type(a) is type(b)`，杜绝 `True == 1` 与 `1 == 1.0`；`object_pairs_hook` 拒绝重复键。
- 缺文件、缺 `out/`、表头错、JSON 半截、多余文件/目录、乱码文件、输入被改等异常全部在各 check 内捕获，stdout 单行输出合法 checks JSON 并退出码 `1`，绝不退出码 `2`。

## 作者验证

- `revision`: `1`。
- 在仓库根目录执行 `python -X utf8 bench.py check lesson-refund-audit`：退出码 `0`，`verified: true`，参考解 `8/8`，反例 `2/8`；原始 stdout 已保存至 `evaluation/check-evidence.json`。
- 反例（`solve(workspace, wrong_sick_exemption=True)` 模拟 B 口径“病假也不豁免、临时请假一律扣 1 半单位”，`corrections.csv` 保持正确）实际失败的 check IDs：`consumption_usage`、`sick_leave_exemption`（即 `negative_check`）、`refunds_approved`、`refunds_pending`、`summary_json`、`cross_artifact_consistency`（共 6 项；`inputs_preserved` 与 `fact_corrections` 通过，整体 `passed: false`）。多列失败是因为真实取消病假豁免后不仅改变 `leave_deduct_half` 报告列，也真实消耗了更多购买池，进而影响剩余购买池与退费金额；`sick_leave_exemption` 本身独立稳定失败。
- `/tmp/test_lesson-refund-audit.py` 独立自测（未留在任务目录）全部通过：
  - 格式等价：打乱 CSV 行序/列序、加 BOM、整数加前导零、JSON 逆序键序/改缩进/加 BOM 后，`grade.py` 退出码 `0` 全过。
  - 类型严格：JSON 整数改布尔/浮点、重复 JSON 键、CSV 整数写浮点/逗号/布尔字样、重复主键均返回退出码 `1` 且输出合法 JSON。
  - 敏感性：5 处独立篡改（`used_purchased_half` 改动、病假学员 `leave_deduct_half` 改动、`refunds_approved` 与 `refunds_pending` 金额改动、`corrections.csv` 加重复行）每次均退出码 `1`。
  - 容错性：删单文件、删 `out/`、表头错、JSON 半截、多余文件、多余子目录、乱码 CSV、改 `inputs/` 共 8 种场景全部退出码 `1`（非 2）且 stdout 可解析为合法 checks JSON。
  - 性能：`reference.py` 单次子进程实测约 `0.019` 秒，`grade.py` 单次约 `0.017` 秒，均远小于 5 秒。

<!-- LIVE_RESULTS -->
