# 季度渠道返利清算（rebate-settlement-close）

## 出题动机

渠道返利季度关账要求合并 A 版制度与 N-01/N-02/N-03 的部分覆盖修订，并纠正括号中的客观换算错误。终态涉及发货窗口、退货 80% 冲减、华东贴息、按发货日集团变更、超额累进和 A 级封顶。rev2 进一步要求把合并后的规则编码为固定 schema 的声明式 DSL，而非只对公开订单写一次性脚本，从而检验规则抽象和新实体泛化能力。全部经销商、订单与沟通材料均为原创合成数据，无真实私人信息，可公开分享；使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

`grade.py` 不 import `reference.py`，内置独立 DSL 求值器。共 9 个 check：

1. `inputs_preserved`：公开 `inputs/`（含 `dsl_spec.md`）文件集合及字节完全不变。
2. `fact_corrections`：3 行 `corrections.csv` 的编号、格式与值精确正确（600/40/8000）。
3. `order_audit`：公开订单过滤、原因码和计入贡献与 `expected.json` 一致。
4. `settlement_basis`：公开集团归属、退货冲减、区域扣减和 basis 与期望一致。
5. `settlement_rebate`（`negative_check`）：公开累进返利、封顶金额及 capped 边界与期望一致。
6. `cross_artifact_consistency`：5 个交付文件集合、summary 严格类型、跨表计数/总额/capped 集合均自洽且符合期望。
7. `rules_schema`：`rebate_rules.json` 固定键、窗口/舍入/归属枚举、严格整数、null、档位顺序和唯一性合法。
8. `rules_public_consistency`：评分器执行候选 DSL，在公开输入重算的 settlement、order_audit、summary 与候选交付完全一致。
9. `rules_hidden_variants`：同一 DSL 在 `evaluation/fixtures/` 的 3 组全新经销商输入上重算，并逐字段匹配独立计算的期望。

隐藏变体覆盖：恰好 100,000,000 与 300,000,000 分档位；A 级返利恰好等于封顶不标记、超过封顶才截断；退货导致净额截 0；发货日恰等于集团变更生效日；华东与非华东对照；窗口起止的跨时区等价时刻。隐藏期望由 `/tmp/build_rebate_rev2_fixtures.py` 的另一套按经销商显式分段算法生成，再与参考求值器交叉核对，不是评分器自证。

CSV 接受行序/列序变化与 UTF-8 BOM，按主键排序；整数按整数值比较，拒绝小数、千分位和重复主键。JSON 接受键序、空白与 BOM 差异，但拒绝重复键、额外键及布尔/浮点冒充整数。缺文件、坏表头、坏 JSON、非法 DSL 等均在各 check 内捕获，退出码 1，stdout 为单行 checks JSON。

参考解 `9/9`。反例把 B 级错误设为统一 1,000,000 分封顶，且公开产物由同一错误 DSL 生成，得 `6/9`；实际失败 `settlement_rebate`、`cross_artifact_consistency`、`rules_hidden_variants`，而 `rules_public_consistency` 保持通过。

## 作者验证

- revision 2；在仓库根目录运行指定 Python 的 `bench.py check rebate-settlement-close`，退出码 0、`verified: true`；原始 stdout 已覆盖到 `evaluation/check-evidence.json`。
- `/tmp/test_rebate-settlement-close.py`（共用驱动 `/tmp/test_rev2_dsl.py`）实测：格式等价全过；summary 布尔类型和 DSL 布尔整数均失败；5 组敏感性、5 组容错（缺 DSL、删 out、坏表头、半截 JSON、额外 DSL 键）全部退出码 1 且输出可解析。
- 公开参考产物与 rev1 `expected.json` 逐字段相同；3 组隐藏夹具的独立期望、边界断言与参考求值交叉核对全部通过。
- 实测 reference `0.0230s`、grade `0.0227s`，均小于 5 秒。

## 难度加深与 revision 说明

初版 revision 1 只需对公开输入按终态公式计算一次，强模型硬算即可全过，区分度不足。revision 2 新增规则 DSL 编码、公开 DSL/产物一致性、新经销商与边界组合泛化三层能力；交付从 4 个增加到 5 个文件，公开业务终态及 3 处事实纠错保持不变。rev1 证据保留在 [results/rebate-settlement-close/20261225T065904Z-rebate-settlement-close-0d3ba3e2](../../results/rebate-settlement-close/20261225T065904Z-rebate-settlement-close-0d3ba3e2/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `5` 次，工具调用 `6` 次，耗时 `13.208` 秒；开始时间（UTC）`2026-12-25T07:47:08+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `f3bb30bcaff3c97327747dbfd3b9ee265d5a9ed2548af4cb33f3f776e0b75883`。
- 共享证据目录：[results/rebate-settlement-close/20261225T074708Z-rebate-settlement-close-1cb8437d](../../results/rebate-settlement-close/20261225T074708Z-rebate-settlement-close-1cb8437d)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/rebate-settlement-close/20261225T065904Z-rebate-settlement-close-0d3ba3e2`（题目 revision `1`）：状态 `completed`，评分 `7/7`。
  - `results/rebate-settlement-close/20261225T074708Z-rebate-settlement-close-1cb8437d`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
