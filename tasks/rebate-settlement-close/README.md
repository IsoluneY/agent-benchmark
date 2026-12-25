# 季度渠道返利清算（rebate-settlement-close）

## 出题动机

渠道返利季度关账是典型的多源规则合并与精确财务计算场景：基础制度（A 版）与后续三份正式修订通知（N-01 A、N-02 B、N-03 C）存在部分覆盖关系（如退货 100% 冲减被部分推翻为 80%、统一封顶 8,000,000 分被推翻为 A 级 10,000,000 分且 B/C 不封顶、贴息扣减仅限华东），同时正式通知中夹带括号换算注解的客观事实错误（如 6% 误注为 60 bp），群里还有闲聊、口头提议与未签发草稿干扰，前人留下的半成品脚本又使用全额累进、下单日归属、100% 退货冲减等错误口径。本题检验 Agent 的正式修订效力识别、部分覆盖合并、客观换算自纠正、集团变更按发货日归属、窗口开闭与排除原因优先级、超额累进与条件封顶及跨表勾稽能力。所有材料（含经销商、订单、IM 记录）均为原创合成数据，不含任何真实私人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`task.json` 的 `negative_check` 为 `settlement_rebate`。`grade.py` 共 7 个 check（每个独立 `try/except Exception` 包裹，不 import `reference.py`，不执行候选脚本）：

1. `inputs_preserved`：`workspace/inputs` 与原始 `inputs/` 文件相对路径集合完全一致且逐文件字节一致。
2. `fact_corrections`：`corrections.csv` 恰好 3 行、无重复 `ref_id`、`ref_id` 集合恰为 `{"N-01","N-02","N-03"}`，`corrected_value` 匹配无正号无前导零整数格式且精确等于期望字符串（`"600"`、`"40"`、`"8000"`）。同时 `corrections.csv` 属于规定交付文件集合。
3. `order_audit`：`order_audit.csv` 的 `included`、`exclude_reason`（`""` / `"not_delivered"` / `"outside_window"` 及判定优先级）与 `counted_basis_cents` 与期望逐行一致（按 `order_id` 排序，拒绝重复主键）。
4. `settlement_basis`：`settlement.csv` 中 `dealer_id, group_id, tier, basis_cents` 与期望一致，检验发货日集团归属（含 `group_change.csv` 生效边界与跨 12-01 零点订单）、80% 退货冲减、华东专属贴息扣减及下限 0。
5. `settlement_rebate`（`negative_check`）：`rebate_before_cap_cents, rebate_cents, capped` 与期望一致，检验超额累进分段与整体四舍五入、第三档正确 bp、A 级 10,000,000 分封顶与 B/C 不封顶。
6. `summary_json`：`summary.json` 用 `strict_equal`（先比 `type` 再递归比内容，拒绝 `True == 1`、`1 == 1.0`）与期望严格一致，JSON 解析用 `object_pairs_hook` 拒绝重复键。
7. `cross_artifact_consistency`：验证 `out/` 下条目集合恰为规定的 4 个文件（无多余文件/子目录），候选自身 `summary.json` 与 `settlement.csv` 行数、总额、`capped_dealer_ids` 排序集合自洽，`order_audit.csv` 的 `included` 与 `exclude_reason` 空/非空关系一致，并与期望汇总一致。

边界真实触发（已在生成与独立验证脚本中断言）：`basis_cents == 300,000,000`（A 级返利恰好等于封顶 10,000,000 分，`capped="false"`）与超过封顶样本；`2026-11-01T00:00:00+08:00` 起点与 `2026-11-30T23:59:59+08:00` 计入、`2026-12-01T00:00:00+08:00` 排除；`effective_date` 为 `2026-11-01` 与 `2026-12-01` 的集团变更及下单日早于变更日但发货日晚于变更日的订单；非 `delivered` 且时间窗外订单验证 `not_delivered` 原因优先级；无计入订单经销商的 `group_id` 回退。

格式等价与容错规则：
- CSV 以 `encoding="utf-8-sig"`（接受 BOM）和 `csv.reader(..., strict=True)` 读取，按列名映射（接受列顺序不同），行顺序不限（按主键排序），拒绝重复表头、错误列名集合、重复主键与宽度不符的行。
- 整数列用 `^[+-]?\d+$` 匹配后转 `int` 比较（接受前导零，拒绝 `120.0`、千分位逗号、布尔字样）；`corrected_value` 额外严格无前导零并精确等于期望字符串；`capped`/`included` 为字符串 `"true"`/`"false"`。
- JSON 允许任意空白、缩进、键顺序与 UTF-8 BOM；但严格键集合与值类型（整数与布尔、浮点区分），拒绝重复 JSON 键。
- 候选产物缺失、整个 `out/` 缺失、CSV 表头错误或乱码、JSON 半截、多余文件/目录、修改 `inputs/` 等所有异常均被捕获为对应 check `passed: false` 并退出码 `1`，stdout 输出单行合法 JSON（绝不退出码 2）。

## 作者验证

- `revision`: `1`。
- 在仓库根目录执行 `python -X utf8 bench.py check rebate-settlement-close`：退出码 `0`，`verified: true`，参考解 `7/7`，反例 `4/7`；完整原始输出已写入 `evaluation/check-evidence.json`。
- 反例（`evaluation/negative.py` 调用 `solve(workspace, obsolete_rebate=True)` 使用旧版全额累进与全等级统一 8,000,000 分封顶，保持 `corrections.csv` 与 `basis_cents` 正确）实际失败的 check IDs：`settlement_rebate`（即 `negative_check`）、`summary_json`、`cross_artifact_consistency`。`inputs_preserved`、`fact_corrections`、`order_audit`、`settlement_basis` 保持通过。
- 独立自测脚本 `/tmp/test_rebate-settlement-close.py`（未留在任务目录内）验证结论：
  - 格式等价：打乱全部 CSV 行序与列序、加 UTF-8 BOM、业务整数列加前导零、JSON 改缩进与逆序键序并加 BOM 后，`grade.py` 退出码 `0` 且全过。
  - 类型严格：将 `summary.json` 整数字段改为布尔 `true` 或浮点、写入重复 JSON 键、CSV 整数列写 `"120.0"`/`"1,200"`/`"true"` 或追加重复主键行，均返回退出码 `1` 且 stdout 为合法 checks JSON。
  - 敏感性：5 处独立篡改（订单 `included` 翻转、`basis_cents` +1、`capped` 翻转、`total_rebate_cents` +1、`corrected_value` 改错）每次均退出码 `1`。
  - 容错性：分别模拟删除单个交付文件、删除整个 `out/`、CSV 表头写错、JSON 半截字符串、多余文件、多余子目录、非 UTF-8 乱码 CSV、篡改 `inputs/` 文件，每次退出码均为 `1`（非 2），stdout 均为可解析的合法 JSON，篡改 `inputs/` 时精准命中 `inputs_preserved`。
  - 边界敏感性：把 `r3_bp` 换成括号错值、退货冲减换回 100%、贴息 bp 换成错值、贴息扩到非华东区均改变最终 `settlement.csv`。
  - 性能：`reference.py` 单次子进程实测约 `0.018` 秒，`grade.py` 单次约 `0.016` 秒，均远小于 5 秒（`bench.py` 的 45 秒上限更不在话下）。

<!-- LIVE_RESULTS -->
