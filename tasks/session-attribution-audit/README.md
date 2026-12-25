# 用户行为会话切割与触点归因审计（session-attribution-audit）

## 出题动机

增长与财务对账需要从规则修订链中恢复会话终态：过滤 bot、EMP-T 与测试标签，按 UTC 和同秒 event_id 排序，1800 秒包含边界切会话，last-touch 归因，首事件 UTC+8 计费日，以及保留 0 会话账号。rev2 进一步要求把这些规则编码为固定 schema 的声明式 DSL，并接受新账号隐藏输入检验。所有账号与事件均为原创合成数据，不含真实用户或私人信息；使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`grade.py` 使用独立解释器，不 import reference。共 9 个 check：

1. `inputs_preserved`：公开输入及新增 `dsl_spec.md` 文件集合/字节不变。
2. `fact_corrections`：N-01/N-02/N-03 的 1800/1200/28800 三处纠错严格正确。
3. `session_partition`（`negative_check`）：公开 session ID、UTC 起止、事件数与切割边界符合期望。
4. `last_touch_attribution`：公开渠道归因及 billing_day 均符合期望；原 rev1 的 billing_day 独立检查合并于此以保持 9 项。
5. `account_summary`：非 EMP-T 账号全集、0 会话账号和事件数正确。
6. `cross_artifact_consistency`：5 个交付文件、summary 严格类型、会话/账号/总计三层汇总自洽且符合期望。
7. `rules_schema`：DSL 固定键、枚举、布尔、非负整数、过滤字段和两种时间格式严格合法。
8. `rules_public_consistency`：候选 DSL 在公开输入重算的 sessions、account_summary、summary 与公开交付完全一致。
9. `rules_hidden_variants`：DSL 在 3 组新账号夹具上执行，与独立期望逐字段一致。

隐藏变体覆盖：相邻间隔恰好 1800 不切、1801 切开，连续多个 1800 秒的链式会话；同秒跨 `Z`/`+08:00` 格式且 event_id 决胜；首事件在 UTC 15:59:59 与 16:00:00 的计费日差异；全 bot 与全 `_test` 账号保留 0 行，EMP-T 整组剔除，正常/test/bot 混合。隐藏期望由 `/tmp/build_session_rev2_fixtures.py` 独立重放算法生成并断言边界，再与参考求值交叉核对。

CSV 接受行/列重排和 BOM，整数使用十进制非负文本并按值比较，拒绝重复主键与坏表头；JSON 接受键序、空白和 BOM，但严格类型、拒绝重复键。缺文件、删 out、坏 JSON、非法 DSL 等均捕获为 check 失败，退出码 1，stdout 为单行 JSON。

参考解 `9/9`。反例把间隔改成 1200 秒，公开产物由同一错误 DSL 生成，得 `4/9`；实际失败 `session_partition`、`last_touch_attribution`、`account_summary`、`cross_artifact_consistency`、`rules_hidden_variants`，schema 与公开一致性保持通过。

## 作者验证

- revision 2；指定 Python 执行 `bench.py check session-attribution-audit` 退出码 0、`verified: true`，原始 stdout 在 `evaluation/check-evidence.json`。
- `/tmp/test_session-attribution-audit.py`（共用驱动 `/tmp/test_rev2_dsl.py`）：格式等价全过；JSON/DSL 类型混同、5 组关键篡改和 5 组坏候选均被拒绝，所有坏候选退出码 1 且 stdout 可解析。
- 公开 sessions/account_summary/summary 与 rev1 expected 完全一致；3 组隐藏变体独立期望及参考求值交叉核对通过。
- 实测 reference `0.0193s`、grade `0.0232s`，均小于 5 秒。

## 难度加深与 revision 说明

revision 1 只对公开事件静态切分，初版模型一次硬算即可全过。revision 2 新增固定 DSL 规则编码、公开重算一致性和新账号/新时间边界泛化，交付从 4 个增加到 5 个文件，业务终态及三处事实纠错保持不变。rev1 证据保留在 [results/session-attribution-audit/20261225T065913Z-session-attribution-audit-b952d590](../../results/session-attribution-audit/20261225T065913Z-session-attribution-audit-b952d590/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `3` 次，工具调用 `3` 次，耗时 `6.555` 秒；开始时间（UTC）`2026-12-25T07:47:17+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `5f190a7d7b1989fb1f4dff8ef8077ee61f32386eda9593da113f353c8ee629e5`。
- 共享证据目录：[results/session-attribution-audit/20261225T074717Z-session-attribution-audit-4dd833b7](../../results/session-attribution-audit/20261225T074717Z-session-attribution-audit-4dd833b7)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/session-attribution-audit/20261225T065913Z-session-attribution-audit-b952d590`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/session-attribution-audit/20261225T074717Z-session-attribution-audit-4dd833b7`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
