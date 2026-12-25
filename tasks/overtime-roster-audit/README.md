# 跨零点排班工时与加班费核算

## 出题动机

薪酬核算中最容易出错的是跨零点班次的日期边界、迟到豁免与提前打卡封顶的多轮修订、补卡单与原始打卡的优先级，以及调休抵扣范围和夜班津贴口径变更。本题中 A（15 分钟豁免、22-06 重叠分钟折算夜班津贴）、B（30 分钟豁免、调休抵所有加班）与 C（10 分钟豁免、30 分钟提前上限、调休仅抵 1.5 倍、跨零点固定 5000 分夜班津贴）层层部分覆盖，且三条正式通知各藏 1 处括号秒数换算错。题目检验候选 Agent 的规则合并、精确分钟与整数分费率运算（无浮点舍入误差）、缺卡异常与补卡优先级处理及跨产物汇总自洽能力。全部员工、排班、打卡均为原创合成数据，不含真实个人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

共 8 个 check：

- `inputs_preserved`：`workspace/inputs` 文件集合与字节和原题 `inputs/` 完全一致。
- `fact_corrections`：`corrections.csv` 恰好 3 行、无重复 `ref_id`、`ref_id` 集合精确为 `N-01/N-02/N-03`，`corrected_value` 精确等于 `"900"`、`"1800"`、`"1800"`（`N-01/N-02` 虽被覆盖仍须登记）。
- `payroll_minutes`：`payroll.csv` 每位员工（覆盖 `employees.csv` 全员、主键唯一）的 `regular_min/ot15_min/ot20_min/ot30_min/comp_used_min/ot15_bill_min` 与期望一致（含抵扣前 `ot15_min` 与只抵 1.5 倍的规则）。
- `payroll_pay`：`payroll.csv` 的 `employee_id` 与 `pay_cents` 与期望一致（检验 1/1.5/2/3 倍整数分钟费率公式，且 `pay_cents` 不含夜班津贴）。
- `night_allowance`：`payroll.csv` 的 `night_allowance_cents` 列以及 `summary.json` 的 `total_night_allowance_cents` 与期望一致（排班跨本地日期且 `work_min >= 240` 发固定 5000 分）。本题为 `task.json` 指定的 `negative_check`。
- `exceptions`：`exceptions.csv` 精确匹配全部 `missing_punch`（员工+班次主键唯一、reason 正确），且 `summary.json` 的 `exception_count` 一致。
- `summary_totals`：`summary.json` 顶层键集合精确为 9 个，除夜班总额外的 8 个汇总值经 `strict_equal` 与期望一致（类型严格为 JSON int）。
- `cross_artifact_consistency`：`out/` 精确 4 个文件；候选 `summary.json` 的全部 9 项合计与自身 `payroll.csv`/`exceptions.csv` 加总一致；每位员工 `ot15_bill_min = ot15_min - comp_used_min`，且 `pay_cents` 可由候选自身分钟列与输入时薪按公式精确重算得到。

参考解得分：`8/8`。反例（`negative.py`）仅把夜班津贴切回 A 旧规“22:00-06:00 重叠分钟 × 20 分/分钟”，并同步更新 `summary.json` 的 `total_night_allowance_cents`，其余工资、工时、异常完全不变且内部自洽，稳定得 `7/8`，仅失败 `night_allowance` 一项。

格式等价规则：CSV 使用 `utf-8-sig` 和 `strict=True` 读取，按列名映射、按主键排序，接受 BOM、列序/行序差异和空白差异，拒绝重复主键、缺列/多列与行列不齐；非负整数列必须匹配 `^\d+$`（拒绝小数、千分位、布尔字样）；JSON 用 `object_pairs_hook` 拒绝重复键，`strict_equal` 先比类型再比内容，拒绝布尔与整数混同或浮点。`inputs/` 不得修改。

## 作者验证

- Revision：`1`。
- 运行 `python -X utf8 bench.py check overtime-roster-audit`：退出码 `0`，`verified: true`，参考解 `8/8`、反例 `7/8`（仅 `night_allowance` 失败）。stdout 原样保存于 `evaluation/check-evidence.json`。
- 在 `/tmp/test_overtime-roster-audit.py` 完成验证：打乱 CSV 行/列序、加 BOM、改 JSON 键序与缩进后仍 8/8 通过；JSON 整数改布尔/浮点/字符串及 CSV 金额写小数均使对应 check 失败、退出码 1；5 组关键篡改（pay_cents、ot15_min、夜班津贴列、删异常行、改输入员工文件）和 6 组容错场景（缺交付文件、删 `out/`、错表头、半截 JSON、重复 JSON 键、corrections 重复 `ref_id`）全部退出码 1（非 2）且 stdout 为合法单行 JSON。`reference.py` 与 `grade.py` 单次耗时均约 0.02 秒（< 5 秒）。
- 数据边界：迟到正好 10 分钟与 11 分钟、提前 5/30/40 分钟、跨零点 `work_min` 正好 240 与 239、同日 21:00-23:59 夜班、缺卡无补单/仅空卡/补卡救回/补卡覆盖正常打卡/多补卡单取最小 `request_id`、只有周末节假日加班且调休余额充足的员工（`comp_used_min=0`）均真实触发；另在独立小样本上手工核算固定期望值（`regular_min=1919, ot15_min=59, comp_used_min=10, pay_cents=398500, night_allowance_cents=5000`）通过。

<!-- LIVE_RESULTS -->
