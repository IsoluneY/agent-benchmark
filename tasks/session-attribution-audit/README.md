# 用户行为会话切割与触点归因审计

## 出题动机

本场景取自增长与商业化数据治理中的真实痛点：多轮渠道结算规则在 IM 群里反复变更，通知中夹杂口算错误的单位换算括号注解，前人交接的草稿又混用了 first-touch、未剔除内部账号、直接截字符串日期等过时或错误口径。题目检验候选 Agent 的以下能力：识别正式修订标记并按部分覆盖原则合并 A→B→C 规则链；正确处理 `Z` 与 `+08:00` 混合时区时间戳、同秒并列打破与 1800 秒临界间隔；区分通知后覆盖业务规则与仍须独立登记的客观换算错误；交付严格结构与跨文件自洽的 CSV/JSON 结果。全部数据均为原创合成数据，不含任何真实用户或私人信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

共 8 个 check（数量 7~8 个，ID 唯一）：

- `inputs_preserved`：`workspace/inputs` 文件集合与每个文件字节与原题 `inputs/` 完全一致（含 `handoff/`）。
- `fact_corrections`：`out/corrections.csv` 恰 3 行、无重复 `ref_id`、`ref_id` 集合恰为 `N-01/N-02/N-03`，`corrected_value` 精确等于正确整数字符串（`1800`、`1200`、`28800`）。
- `session_partition`：`sessions.csv` 的 `session_id/account_id/start_utc/end_utc/touch_count` 与期望一致（检验过滤链、1800 秒不切开/1801 秒切开、三位序号与 UTC 格式）。
- `last_touch_attribution`：`session_id` 与 `attributed_channel` 与期望一致（检验 last-touch 与同秒 `event_id` 字典序最大打破规则，以及 `_test`/bot 事件不抢占末触点）。本题为 `task.json` 指定的 `negative_check`。
- `billing_day`：`session_id` 与 `billing_day` 与期望一致（首事件 UTC+28800 秒后的北京时间日期）。
- `account_summary`：`account_summary.csv` 精确匹配：覆盖所有非 `EMP-T` 账号（含 0 会话账号填 0），不含 `EMP-T` 账号。
- `summary_json`：`summary.json` 键集合与 4 个整数值严格等于期望（`strict_equal` 先判类型再递归比对）。
- `cross_artifact_consistency`：`out/` 文件集合精确为 4 个交付文件；候选自身的会话、账号汇总与 JSON 计数/求和/最大值互相自洽，且非渠道汇总与期望一致。

参考解得分：`8/8`。反例（`negative.py`）沿用 `N-01` 的 first-touch 归因，其余全部正确，稳定得 `7/8`，且仅失败 `last_touch_attribution` 一项。

格式等价规则：CSV 使用 `utf-8-sig` 读取（接受 BOM），按列名映射（接受列顺序不同），按主键排序比对（接受行顺序不同），先拒绝重复主键、重复/多余/缺失列与行列数不符；整数列要求十进制非负整数字符串（`^\d+$`）并按整数值比对（拒绝 `3.5` 等浮点写法）；JSON 用 `object_pairs_hook` 拒绝重复键、接受任意空白与键顺序，但用 `strict_equal` 拒绝 `true`/`1` 混同与浮点代替整数。候选 `out/` 下不得有多余文件，`inputs/` 不得做任何改动。

## 作者验证

- Revision：`1`。
- 运行 `python -X utf8 bench.py check session-attribution-audit`：退出码 `0`，`verified: true`，参考解 `8/8`、反例 `7/8`（仅 `last_touch_attribution` 失败）。stdout 原样保存在 `evaluation/check-evidence.json`。
- 在 `/tmp/test_session-attribution-audit.py` 完成额外验证：打乱 CSV 行序/列序、加 UTF-8 BOM、反转 JSON 键序并改缩进后评分仍退出码 0 全过；JSON 整数改为布尔/浮点/字符串或 CSV 整数写成小数均触发退出码 1；5 组关键篡改（末触点渠道、事件数、计费日期、summary 总数、篡改输入文件）与 6 组容错场景（删单文件、删整个 `out/`、坏 CSV 表头、半截 JSON、重复 JSON 键、corrections 重复行）均返回退出码 1（非 2）且 stdout 为单行合法 checks JSON。`reference.py` 与 `grade.py` 单次耗时均约 0.02 秒（< 5 秒）。
- 数据边界断言：精确 1800 秒相邻间隔 23 处、1801 秒间隔 8 处、同秒跨格式并列会话 19 个、billing_day 与 UTC 日期不同的会话 127 个、全事件被过滤但保留 0 值行的非 `EMP-T` 账号存在。

<!-- LIVE_RESULTS -->
