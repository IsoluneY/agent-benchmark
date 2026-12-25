# 教培消课台账重建与退费清算（lesson-refund-audit）

## 出题动机

教培消课与退费需要合并多版本规则，并处理签退优先去重、病假凭证空白、240 分钟临界、购买/赠送池按时间序消耗、服务费元转分、80% 严格阈值和 approved/pending 分流。rev2 要求把这些终态规则编码为固定 schema DSL，再同时交付公开计算产物，防止只对约 1500 行公开打卡硬算。全部学员、课包与打卡均为原创合成数据，无真实私人信息；使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`grade.py` 自带独立求值器，不 import reference。共 9 个 check：

1. `inputs_preserved`：公开输入（含 `dsl_spec.md`）路径和字节不变。
2. `fact_corrections`：3 处纠错值 100/500/240 及编号、无前导零格式精确正确。
3. `consumption_usage`（`negative_check`）：完整 consumption 与期望一致，涵盖原 rev1 的池消耗和病假/leave 字段检查。
4. `refunds_approved`：approved 学员集合、实付单价、违约金及退费金额正确。
5. `refunds_pending`：pending 单独分表且用同一公式预估。
6. `cross_artifact_consistency`：6 个交付文件、消费池算术、退费表和 summary 严格类型/计数/合计自洽并匹配期望；原 rev1 独立 summary 校验合并在此。
7. `rules_schema`：DSL 固定键、去重/顺序/状态枚举、整数、布尔和阈值结构合法。
8. `rules_public_consistency`：DSL 在公开输入重算的 3 张业务 CSV 与 summary 和候选交付完全一致。
9. `rules_hidden_variants`：在 3 组未公开新学员夹具上执行 DSL，与独立期望逐字段比较。

隐藏变体分别覆盖：纯空白病假凭证不豁免、非空白病假豁免、提前 239/恰好 240 分钟、全未签退组；购买池在时间序中段耗尽转赠送、恰好 80% 不罚与超过 1 半单位触发；签退优先、同秒 checkin_id 决胜、试听不扣，以及服务费进入 half-up 单价。`/tmp/build_lesson_rev2_fixtures.py` 用独立多阶段选择和显式扣池逻辑生成期望，断言上述边界，并与参考求值交叉核对。

CSV 接受 BOM、行/列顺序变化，按 student_id/ref_id 比较并拒绝重复键；整数按数值比较但拒绝浮点文本。JSON 接受键序、空白和 BOM，`strict_equal` 拒绝布尔/整数或浮点/整数混同并拒绝重复键。坏候选均退出 1 且输出合法单行 checks JSON。

参考解 `9/9`。反例使用先赠后买顺序，公开产物由同一错误 DSL 生成，得 `4/9`；实际失败 `consumption_usage`、`refunds_approved`、`refunds_pending`、`cross_artifact_consistency`、`rules_hidden_variants`，schema 与公开一致性仍通过。

## 作者验证

- revision 2；指定 Python 执行 `bench.py check lesson-refund-audit` 退出码 0、`verified: true`，原始输出在 `evaluation/check-evidence.json`。
- `/tmp/test_lesson-refund-audit.py`（共用驱动 `/tmp/test_rev2_dsl.py`）：格式等价全过；严格类型、5 组敏感性和 5 组容错均通过测试，坏候选退出码全部为 1。
- 新求值器公开结果与 rev1 expected 的 CSV/JSON 完全一致；3 组隐藏夹具独立期望与参考求值一致。
- 实测 reference `0.0192s`、grade `0.0229s`，均小于 5 秒。

## 难度加深与 revision 说明

revision 1 只检查公开输入的一次性台账计算，初版模型可直接写脚本全过。revision 2 新增声明式规则抽象、公开产物与 DSL 一致性以及新学员隐藏变体泛化，交付从 5 个增加到 6 个文件，业务终态与事实纠错不变。rev1 证据见 [results/lesson-refund-audit/20261225T065904Z-lesson-refund-audit-6df87129](../../results/lesson-refund-audit/20261225T065904Z-lesson-refund-audit-6df87129/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `3` 次，工具调用 `3` 次，耗时 `9.514` 秒；开始时间（UTC）`2026-12-25T07:47:08+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `9cefc9cf61092f153d348f0088bcfc8e9857e50def26a9d9d3d2c19f08b111dd`。
- 共享证据目录：[results/lesson-refund-audit/20261225T074708Z-lesson-refund-audit-3b293cf2](../../results/lesson-refund-audit/20261225T074708Z-lesson-refund-audit-3b293cf2)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/lesson-refund-audit/20261225T065904Z-lesson-refund-audit-6df87129`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/lesson-refund-audit/20261225T074708Z-lesson-refund-audit-3b293cf2`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
