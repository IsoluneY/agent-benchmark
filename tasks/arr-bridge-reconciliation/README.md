# SaaS 收入桥接事件溯源重放与撤回核对

## 出题动机

SaaS 月度 MRR 桥接不能只把事件静态分类求和，还必须按业务发生顺序维护每个目标事件的剩余净额。rev2 在 rev1 的多源政策修订、主体映射、汇率税率、45 天边界和集团对冲之上，升级为事件溯源重放：先按 checkpoint 截断，再处理幂等重发、同刻决胜、顺序依赖、full/partial 撤回、无效撤回、正负 compensation，最后执行集团 new/churn 对冲与跨表勾稽。`N-01`、`N-02`、`N-03` 的部分覆盖关系及各自一处括号换算错误继续保留，半成品仍是不可照搬的静态 B 口径。

全部输入、事件、人物与 IM 记录均为原创合成数据，不含真实私人数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

终态核心口径（详见 `prompt.md`）：
- 仅处理 `ts_utc < 2026-12-01T00:00:00Z` 的事件，本期重放区间为 `[2026-11-01T00:00:00Z, checkpoint)`；checkpoint 后的事件先完全忽略，不参与去重、重放或 rejected。
- 同 `dedup_key` 只保留最早 `ts_utc`，同刻取 `event_id` 字典序最小者；随后严格按 `(ts_utc,event_id)` 重放。普通事件沿用最终分类、外币含税分先折人民币再扣 6% 税的规则，`tax_bp=600`、`avg_rate_bp=72000`、`threshold_sec=3888000`。
- `reversal` 必须冲减目标原类别并维护 `remaining_net_cents`；full 撤回全部剩余净额，partial 撤回指定净额。拒绝原因按 `unknown_target → invalid_target_type → out_of_period_target → amount_exceeds_remaining` 优先级确定，拒绝不修改状态。目标在月初前、checkpoint 外或尚未轮到处理均为 `out_of_period_target`。
- `compensation` 带正负号进入 `adjustment`，不参与 new/churn 对冲。集团所有事件重放完成后，仅当 new 与 churn 均为正时以 `offset=min(new,churn)` 对冲；`closing = opening + new + winback + expansion + adjustment - contraction - churn`。
- 客观事实纠正仍为 `N-01="600"`、`N-02="72000"`、`N-03="3888000"`，分别纠正 6% 误注 60 bp、7.20 误注 720 bp、45 天误注 388800 秒。

`grade.py` 共 8 个 check（各自独立 `try/except Exception`，不 import `reference`，不执行候选脚本）：
1. `inputs_preserved`：原始 `inputs/` 文件集合和字节完全一致。
2. `replay_dedup_order`：幂等去重、处理顺序、分类、折算扣税和带符号 adjustment 正确。
3. `reversal_effects`（`negative_check`）：八类 `bridge.csv` 金额包含 full/partial 撤回冲减，且与集团明细勾稽。
4. `rejected_events`：无效撤回按重放顺序登记，事件 ID 与原因优先级精确正确。
5. `group_offsets_closing`：集团 opening、撤回后的 new/churn 对冲及 closing 正确。
6. `summary_json`：精确五键 `group_count`、`opening_mrr_cents`、`closing_mrr_cents`、`net_change_cents`、`rejected_count`，严格整数类型与数值正确。
7. `fact_corrections`：三条客观事实纠正值精确正确。
8. `cross_artifact_consistency`：`out/` 恰好为 `bridge.csv`、`group_bridge.csv`、`rejected_events.csv`、`summary.json`、`corrections.csv` 五个文件；schema、八类桥接、集团求和、含 adjustment 的 closing 恒等式、rejected 数量和 summary 跨产物一致。

边界真实触发（生成与独立验证脚本已断言）：
- `EV-DUP-A/EV-DUP-B` 同 dedup_key、同 ts，保留字典序更小且金额不同的 `EV-DUP-A`；`EV-RESEND-EARLY/EV-RESEND-LATE` 验证保留最早 ts。被忽略重复及 checkpoint 后事件删除后输出不变，把 checkpoint 后撤回移入期内则输出改变。
- full 撤回、同一 `EV-PART-NEW` 两次 partial 撤回至 remaining 0、第三次超额拒绝均真实发生；`EV-PART-UPGRADE` 单次 partial 后 remaining 为 `2820000`，使 partial-as-full 反例不仅改变 rejected，也改变 expansion、closing 和 summary。
- 7 条 rejected 精确覆盖：超额撤回、未知目标、月初前目标、checkpoint 目标、撤回 compensation、撤回 reversal、目标尚未重放；后两类非法目标及顺序依赖不会被静态求和正确处理。
- 正负 CNY/USD/EUR compensation 均进入 adjustment；删除或扰动任一正负补偿事件都会改变输出。
- `EV-CANCEL-REV` 撤回 `EV-HEDGE-CANCEL`，冲减 `11280000` churn 并跨越集团 new/churn 平衡点；消融后最终 new 与 churn 两列均变化，证明它不是无效装饰事件。
- 原 rev1 的恰好 `3888000` 秒与 `3888001` 秒 trial 边界仍保留；把 `3888000` 改为 `3888001` 会改变输出。主体映射、UTC 月边界、先折人民币再扣税及集团对冲规则继续生效。

格式等价与容错规则：CSV 使用 `utf-8-sig` 与 strict reader，按列名映射，允许行序、列序、BOM 和整数前导零差异，拒绝重复表头/主键、列集合错误及非法整数；JSON 接受空白、键序和 BOM，`strict_equal` 严格区分布尔、整数与浮点并拒绝重复键。所有缺文件、坏表头、乱码、截断 JSON、多余文件或目录均在 check 内捕获，输出合法 checks JSON 并退出 `1`（非 `2`）。

## 难度加深与 revision 说明

- `revision` 从 `1` 升至 `2`。`events.csv` 从旧事件字段升级为 10 列事件流，最终共 855 条；rev1 的静态分类求和无法表达幂等重发、目标 remaining、顺序依赖和撤回状态。
- 新增 `rejected_events.csv`，交付由 4 个增至 5 个；桥接新增 `adjustment`，检查由 7 个重组为 8 个，`negative_check` 从 `category_bridge` 改为 `reversal_effects`。
- 反例将合法 partial 错误地按 full 撤回，但仍使用完整状态机生成内部自洽产物，专门检验剩余净额语义而非靠破坏 schema 失败。
- rev1 评测证据保留在 [`result.json`](../../results/arr-bridge-reconciliation/20261225T065904Z-arr-bridge-reconciliation-bed2f566/result.json) 与 [`score.json`](../../results/arr-bridge-reconciliation/20261225T065904Z-arr-bridge-reconciliation-bed2f566/score.json)，未修改旧 `results/` 内容。

## 作者验证

- 在仓库根目录使用指定 Python 运行 `python -X utf8 bench.py check arr-bridge-reconciliation`：退出码 `0`，`verified: true`，参考解 `8/8`，反例 `2/8`；完整 stdout 原样保存于 `evaluation/check-evidence.json`。
- 反例实际失败 check IDs：`replay_dedup_order`、`reversal_effects`、`rejected_events`、`group_offsets_closing`、`summary_json`、`cross_artifact_consistency`；通过项仅为 `inputs_preserved`、`fact_corrections`。
- 正确汇总为 13 个集团，opening `1748766396`、closing `2849457691`、net change `1100691295`、rejected `7`，单位为人民币净额分。
- `/tmp/test_arr-bridge-reconciliation.py`（未留在任务目录）全部通过：
  - `reference.py` 与 `grade.py` 中独立实现的事件状态机全量结果一致，包括去重选择、八类桥接、集团表、5 条生效撤回和 7 条 rejected。
  - 16 个删除/扰动边界均改变输出；被忽略重复和 checkpoint 后事件删除后输出不变，移入 checkpoint 后撤回及修改 45 天等号边界均会改变输出。
  - 格式等价保持 `8/8`；2 个严格类型案例、5 个敏感性案例及 7 个容错案例均按预期通过，损坏产物退出码均为 `1`（非 `2`）。
  - 性能：子进程实测 `reference.py` 约 `0.0230` 秒，`grade.py` 约 `0.0229` 秒，均远低于 5 秒。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**8/8**，整题通过 `true`。
- 实际模型请求 `5` 次，工具调用 `5` 次，耗时 `34.15` 秒；开始时间（UTC）`2026-12-25T07:47:08+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `dea413102af63c5c4d455f8166eb8cd006704204014874cd901fccad4591aff4`。
- 共享证据目录：[results/arr-bridge-reconciliation/20261225T074708Z-arr-bridge-reconciliation-26b6bd99](../../results/arr-bridge-reconciliation/20261225T074708Z-arr-bridge-reconciliation-26b6bd99)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/arr-bridge-reconciliation/20261225T065904Z-arr-bridge-reconciliation-bed2f566`（题目 revision `1`）：状态 `completed`，评分 `7/7`。
  - `results/arr-bridge-reconciliation/20261225T074708Z-arr-bridge-reconciliation-26b6bd99`（题目 revision `2`）：状态 `completed`，评分 `8/8`。
