# 多标段供应商评标与份额分配

## 出题动机

模拟四技术方向（`java`、`frontend`、`qa`、`ops`）框招评标中的多源规则合并与高精度计算：A 旧办法采用含税价口径、50/30/20 权重、70 分履约门槛和第一名 100% 份额；N-01（A）改不含税价折算与限价口径（括号基点注解写错）、N-02（B）改 55/20/25 权重并引入关联回避与分差份额规则（括号厘分阈值写错）、N-03（C）定 50/35/15 权重并降履约门槛到 60 分（括号权重基点注解写错）。`handoff/` 半成品按 A 旧口径与银行家舍入、错误最低价范围生成，具有强误导性。

本题检验：正式修订链部分覆盖合并、Decimal 精确不含税换算与单次 HALF_UP 舍入、资格否决优先级与闭开区间边界、合格集最低价基准、综合分排序与 supplier_id 并列打破、关联回避迭代剔除、份额阈值精确厘分判定以及跨表汇总一致性。材料均为原创合成数据（165 家供应商、250 行报价），无真实私人数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

交付物位于 `out/`，只接受 4 个文件：`scores.csv`、`award.csv`、`summary.json`、`corrections.csv`。共 8 个检查项：

1. `inputs_preserved`：`workspace/inputs` 文件集合与字节与原始 `inputs/` 完全一致。
2. `deliverable_schema`：`out/` 文件集合精确；三份 CSV 表头集合匹配、列数一致；`summary.json` 精确 5 键且整数字段严格为 `int`（非 bool/float）、`failed_tracks` 为字符串数组。
3. `excl_tax_and_qualification`：`scores.csv` 主键 `(track, supplier_id)` 无重复且集合精确；每行 `price_excl_tax_cents`（含被否决行）、`qualified` 字符串与 `disqualify_reason` 与期望一致。
4. `score_formula`：`scores.csv` 主键合法且每行 `total_score_cp` 精确匹配期望整数（被否决行为 `0`，合格行为 Decimal 单次舍入结果）。
5. `award_and_related`：`award.csv` 中标人 `(track, supplier_id)` 集合与 `rank` 精确匹配期望（不检查 `share_pct` 比例值），覆盖关联回避与第一名平分决胜。
6. `share_split`：检查每行 `share_pct` 精确匹配期望比例，并核对各中标方向份额总和为 100（也核对中标行集合完整）。
7. `fact_corrections`：`corrections.csv` 恰好 3 行、无重复 `ref_id`，`corrected_value` 精确为 `"600"`、`"800"`、`"3500"`（拒绝前导零与正号）。
8. `summary_consistency`：`summary.json` 既与期望严格相等，也与候选 `scores.csv`/`award.csv` 内部推导结果自洽。

格式等价规则：CSV 用 `utf-8-sig` 读取，按列名映射，接受列顺序与行顺序任意、UTF-8 BOM 差异；非负整数列接受 `^\d+$` 格式（含前导零如 `00120`），按整数值比对，拒绝 `70.0`、千分位逗号和布尔字样；拒绝重复主键。JSON 接受任意空白与键顺序（拒绝重复键），通过 `strict_equal` 严格区分 `int`/`bool`/`float`。

数据边界与敏感性：包含 `cert_expiry_date == bid_date` 合格与 `2026-11-19` 过期、不含税价恰好等于限价合格与限价 +1 超限价、`perf_cp == 6000` 合格与 `5999` 低履约、多错误命中时的原因码优先级、被否决超低价投标干扰最低价选取、精确 `.5` 的 HALF_UP 与 HALF_EVEN 分歧样本、`related_group_id` 同组第 2 名被剔除后换人的样本、同分按 `supplier_id` 升序决胜样本（frontend）、`diff_cp` 为 780 与 380（处于 80~799 区间，错用 80 阈值必错份额）及恰好 800（含等号边界，frontend）样本；`ops` 方向全否决触发流标（`failed_tracks=["ops"]`）。

参考解得分：8/8。反例得分：7/8。反例在完全正确的结果基础上，仅把非 100% 的两家中标份额从 `70/30` 错写为 `50/50`（中标人集合、`rank`、份额总和 100、`scores.csv`、`summary.json` 均不变），因此只有 `share_split` 一项失败。

## 作者验证

- revision：`1`。
- 在仓库根目录执行 `python -X utf8 bench.py check vendor-award-evaluation`：退出码 0，`verified: true`，参考解 8/8，反例 7/8（仅 `share_split` 失败）。原始 stdout 已原样保存到 `evaluation/check-evidence.json`。
- 额外验证（脚本位于 `/tmp/test_vendor-award-evaluation.py`，未放入任务目录）：
  - 格式等价：打乱三份 CSV 行序与列序、加 UTF-8 BOM、反转 JSON 键序与改缩进、非负整数列加前导零，全部 8/8 通过。
  - 类型严格：将 `summary.json` 4 个整数字段分别改为 `true`/`false`/浮点数均使 `deliverable_schema` 失败并退出码 1；CSV 份额写 `70.0` 判失败；重复主键被拒绝。
  - 敏感性与容错：5 处独立篡改（被否决行不含税价、合格行综合分、中标 `rank`、`summary` 计数、纠错值前导零）加 `inputs/` 篡改均命中目标检查且退出码 1；删单文件、删整个 `out/`、CSV 表头写错、JSON 截断、CSV 行列宽错误均返回退出码 1 与合法单行 JSON。另验证错用 `tax_bp = tax_pct*10` 必挂 `excl_tax_and_qualification`。
  - 耗时：`reference.py` 与 `grade.py` 单次运行均约 0.02 秒（远低于 5 秒上限）。
  - 作者环境未运行真实模型基线，真实基线结果留待主代理填写。

<!-- LIVE_RESULTS -->
