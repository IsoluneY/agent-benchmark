# 仓库波次拣货与冷链截单排程

## 出题动机

仓储大促波次排程中，包裹组标签、冻结放行、线路优先级和冷链截单顺延常被混为一谈；群通知先合并后拆分、先插队后撤销，括号里的 UTC 换算注解还会把创建时间门槛带偏。题目检验候选 Agent 能否：按 `【正式修订 N-0x】` 标记与时间顺序做部分覆盖（撤销 B2 插队、推翻冷链合并但保留放行规则）；用正确时区换算（北京时间 18:00 对应 UTC 10:00，而非括号误注的 12:00）处理 `>=` 闭区间边界；严格按 `(-priority_rank, created_epoch, order_id)` 和班次容量做单订单贪心分配；同时把每单 1 处客观括号换算错误独立登记（含 UTC 时刻字符串格式的 `N-03`）。全部输入为原创合成数据，不含真实业务或私人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

共 8 个 check：

- `inputs_preserved`：`workspace/inputs` 与原题 `inputs/` 文件集合和字节完全一致。
- `fact_corrections`：`corrections.csv` 恰 3 行且 `ref_id` 集合精确为 `N-01/N-02/N-03`，值精确为 `3600`、`1800`、`2026-12-12T10:00:00Z`（N-03 按题面写死的 `YYYY-MM-DDTHH:MM:SSZ` 字符串比对）。
- `shift_assignment`：`waves.csv` 的 `(order_id, shift_id)` 映射与期望一致（检验优先级排序、无 B2 插队、逐单贪心容量与冷藏顺延班次选择）。
- `merge_scope`：`waves.csv` 的 `(order_id, package_group)` 映射与期望一致（仅 ambient 合并，chilled/frozen 为 `PG-order_id`）。本题为 `task.json` 指定的 `negative_check`。
- `unassigned_reasons`：`unassigned.csv` 的 `(order_id, reason)` 与期望一致（`frozen` 与 `no_capacity` 区分准确）。
- `manifest_shift_usage`：`manifest.json` 的 `shift_usage` 列表（按 `shift_id` 排序后比对）各元素键集合与全部 7 个字段值经 `strict_equal` 精确匹配。
- `manifest_totals`：`manifest.json` 顶层键集合精确为 4 个，且 `assigned_count/unassigned_count/unassigned_by_reason` 与期望严格一致。
- `cross_artifact_consistency`：`out/` 文件集合精确为 4 个；`waves.csv` 与 `unassigned.csv` 无交集不重复、并集等于输入全部订单；`manifest.json` 计数、原因分布、`used_*`/`remaining_*` 与候选 CSV 及输入容量池完全自洽；`manifest.json` 整体与期望一致。

参考解得分：`8/8`。反例（`negative.py`）仅把冷链也按 `customer_id + address_id` 合并 `package_group`（A 旧合并口径），其余分配、容量和计数完全正确，稳定得 `7/8`，仅失败 `merge_scope` 一项。

格式等价规则：CSV 用 `utf-8-sig` 与 `csv.reader(strict=True)` 读取，接受列顺序与行顺序差异、UTF-8 BOM，按 `order_id` 排序比对并拒绝重复主键与列集合不符；JSON 拒绝重复键、允许任意空白和键顺序，`shift_usage` 列表顺序亦不影响评分，但元素键集合与整数类型严格检查（`strict_equal` 防 `True == 1`）。`inputs/`（含 `handoff/`）必须保持原样。

## 作者验证

- Revision：`1`。
- 运行 `python -X utf8 bench.py check wave-dispatch-cutoff`：退出码 `0`，`verified: true`，参考解 `8/8`、反例 `7/8`（仅 `merge_scope` 失败）。stdout 原样写入 `evaluation/check-evidence.json`。
- 在 `/tmp/test_wave-dispatch-cutoff.py` 完成验证：CSV 行/列乱序+BOM+CRLF、JSON 反转键序+大缩进后全过；JSON 整数改布尔/浮点/字符串或 CSV 字段篡改均退出码 1；5 组关键篡改（错班次、错包裹组、错分配计数、错未分配计数、改输入订单）与 6 组容错场景（缺文件、缺整个 `out/`、错表头、半截 JSON、重复 JSON 键、坏 corrections）全部返回退出码 1 且 stdout 为单行合法 JSON。`reference.py` 与 `grade.py` 单次耗时均约 0.02 秒（< 5 秒）。
- 数据边界断言：1000 个订单中分配 830 单、`frozen` 未分配 83 单、`no_capacity` 87 单；`pre_approved` 放行的冻结标记订单有 99 单正常参与分配；`created_ts` 恰好 `2026-12-12T10:00:00Z` 的订单全部落入 `12:00:00Z` 及之后班次（含恰好 `12:00:00Z` 的 `SH-04`），生成脚本验证了若误用 12:00Z 门槛或 B2 插队会改变分配结果，验证了冷链合并反例只改变 `package_group`。

<!-- LIVE_RESULTS -->
