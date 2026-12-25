# 采购合同版本链审查与版本化特批豁免审计

## 出题动机

季度法务审查面对的不是静态合同表，而是主合同、先后签署且生效日交错的补充协议、带双日期边界的特批台账和逐合同撤销条款。revision 2 在原有制度合并、单位纠错和红线扫描上加入截止日版本重放，检验 Agent 是否能区分签署顺序与生效顺序、过滤截止日后事实、只评估终版违规，并正确维护豁免、撤销、汇总与放行清单的联动。

全部制度、通知、合同、供应商、信用代码、补充协议与特批均为原创合成数据，不含真实企业或个人隐私，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

交付为 `contract_versions.csv`、`findings.csv`、`revoked_exemptions.csv`、`summary.json`、`cleared_contracts.csv`、`corrections.csv` 恰好 6 个文件。评分器不 import 参考解，而是独立读取原始输入、重放截止日版本并重算违规与特批，随后与 `expected.json` 交叉核对。

共 9 个独立检查项，每项均有异常捕获：

1. `inputs_preserved`：候选 inputs 文件集与字节完全不变，拒绝符号链接。
2. `version_selection`（`negative_check`）：36 份合同的全字段终版严格正确，覆盖三元组排序、连续覆盖和 cutoff 过滤。
3. `findings_detection`：终版 `(contract_id,rule_code,severity)` 集合正确，不重复计算历史版本。
4. `waiver_rules`：信用代码归一、rule_code 匹配、`valid_from<=cutoff<=valid_until`、原始签署日约束及逐合同撤销全部正确。
5. `block_unwaivable`：所有 block 恒 `waived=false`，block 合同集合与 summary 一致。
6. `revoked_exemptions`：实际撤销记录精确，截止日后撤销不混入。
7. `summary_counts`：summary 精确 9 键，8 个计数均为严格 JSON int，另有升序去重字符串列表；计数与独立重放一致。
8. `fact_corrections`：corrections 恰好 N-01/N-02/N-03 三行，值字符串精确且无正号、无前导零。
9. `cross_artifact_consistency`：合并交付 schema 与 cleared 校验；out 文件集精确，版本、findings、撤销、summary、cleared 内部自洽且与独立真值一致。

参考解得分 **9/9**。负例按 `(sign_date,effective_date,amendment_id)` 而非规定顺序重放，并用错误终版生成全部下游产物；实测 **4/9**，失败 IDs 为 `version_selection`、`findings_detection`、`waiver_rules`、`summary_counts`、`cross_artifact_consistency`。CT-003 在错误签署顺序下 prepay 从正确 3500 变成 2800，导致违规消失并连带改变汇总与 cleared；负例的 inputs、block、撤销记录和 corrections 仍正确。

真实边界与反事实断言：

- CT-003 同字段多协议且签署/生效顺序不同，正确终值 3500；负例终值 2800，两种构建结果已断言不同。
- CT-008 从 4500 经 3200 到 2800，原违规消失；CT-033 从 2999 经 3100 到 3500，新产生违规。
- CT-002 的 cutoff 后协议不生效；CT-017 的 cutoff 后撤销不生效；CT-036 多字段在 cutoff 当天生效。
- CT-007 的 `valid_until_date==audit_cutoff` 仍豁免；CT-003 的 EX-026 尚未生效；CT-006 特批过期。
- CT-016 的 EX-010 日期本有效但被 AM-012 撤销，waived 变 false 并退出 cleared；临时移除该撤销后，已断言其恢复 waived=true 且重新进入 cleared。
- CT-015 持日期有效的 data_export 特批仍不可豁免。版本字段还覆盖整数、布尔、空/非空备案号以及 cutoff 当日起效。

格式等价：CSV 使用 utf-8-sig 与 strict reader，接受 BOM、行序和列序变化；普通整数列接受等值十进制写法，拒绝小数/千分位，主键重复被拒绝。corrections 按题面采用更严格字符串格式。JSON 接受 BOM、空白和键序，拒绝重复键，并以 `strict_equal` 防止 bool/int/float 混同。缺文件、整删 out、坏表头、未闭合 CSV、截断 JSON 均逐 check 失败并退出 1。

## 作者验证

- revision：`2`。
- 在仓库根目录运行指定 Python 的 `python -X utf8 bench.py check contract-compliance-screen`：`verified: true`，参考解 9/9，负例 4/9，命令退出 0。最终 stdout 原样保存于 `evaluation/check-evidence.json`。
- `/tmp/test_contract-compliance-screen.py` 实测：3 轮格式等价全部 9/9；summary 计数改 bool/float 均失败；6 组定向篡改均退出 1 且命中目标检查；6 组容错均返回单行合法 JSON 和退出 1；版本链、有效期与撤销反事实断言全部通过。
- 同一自测进程测得 reference 约 `0.0009s`、grade 子进程约 `0.0237s`，均远低于 5 秒。

## 难度加深与 revision 说明

revision 1 的静态合同一次扫描对强模型区分度不足。本次 revision 2 新增 41 条补充协议、截止日有效版本、签署/生效排序陷阱、多字段连续覆盖、特批有效期下界、逐合同撤销以及版本/违规/豁免/cleared 的下游联动，使一次性静态映射无法通过。旧 revision 1 运行结果保留在 [`../../results/contract-compliance-screen/20261225T065921Z-contract-compliance-screen-bed15821/`](../../results/contract-compliance-screen/20261225T065921Z-contract-compliance-screen-bed15821/)，未修改。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `4` 次，工具调用 `4` 次，耗时 `13.692` 秒；开始时间（UTC）`2026-12-25T07:47:38+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `35a0ac4dba7d7f8bb25a85e77c3f360547d1d3316b850b8d82e142bbb5c1ed76`。
- 共享证据目录：[results/contract-compliance-screen/20261225T074738Z-contract-compliance-screen-f15eb16b](../../results/contract-compliance-screen/20261225T074738Z-contract-compliance-screen-f15eb16b)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/contract-compliance-screen/20261225T065921Z-contract-compliance-screen-bed15821`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/contract-compliance-screen/20261225T074738Z-contract-compliance-screen-f15eb16b`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
