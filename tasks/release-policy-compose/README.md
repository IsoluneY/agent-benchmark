# 五段修订支付风控与四输出灰度决策 DSL

## 出题动机

活动支付上线前，风控、增长和平台复核形成 A→B→C→D→E 五段部分覆盖链：风险阈值提议与恢复、VIP 限制、设备拦截、地区灰度新增后撤销、夜间与商户等级费率、人工与优先队列相互组合。revision 3 将原 6 字段、2 输出策略扩展为 10 字段、4 输出决策，检验 Agent 是否能把终态业务优先级编译成声明式 DSL，并用公开实跑、隐藏泛化、8 条变更台账和 3 处事实纠错共同证明正确性。

所有通知、闲聊、字段与测试向量均为原创合成，不含真实私人或商业数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立业务函数、随机 fuzz 和 `bench.py check` 验证。

## 验收设计

`out/` 仅接受 `policy.json`、`test_results.json`、`change_log.csv`、`corrections.csv`。评分器不 import 参考解、不执行候选脚本，而以独立 DSL 解释器实跑策略，并用独立终态业务函数计算公开/隐藏真值，再核对 expected。

7 个检查项：

1. `inputs_preserved`：输入文件集合与字节完全不变。
2. `deliverable_schema`：4 文件集合精确；DSL 节点键集合严格，10 字段白名单与算子合法，decision 恰含 action/gray_percent/fee_bp/queue，int 范围与枚举严格；CSV/JSON 结构合法。
3. `policy_public_vectors`：候选 DSL 在 60 条公开向量上的四字段结果与独立业务复算完全一致。
4. `policy_hidden_vectors`：在 300 条隐藏边界/组合向量上实跑，与独立业务复算一致；隐藏输入与公开输入零重叠。
5. `change_log_status`：8 个固定 rule_id 无缺失/重复，note 非空，kept/modified/repealed 状态正确。
6. `fact_corrections`：恰好 N-01/N-02/N-03 三行，严格字符串值与格式正确。
7. `cross_artifact_consistency`（`negative_check`）：60 条 test_results 的 case_id 完整无重复，每条完整 decision 与候选 policy 实跑严格一致。

参考解 **7/7**。负例保留完全正确的 policy、change_log 和 corrections，仅让 test_results 忽略 D 的 `device_risk=high` reject；实测 **6/7**，只有 `cross_artifact_consistency` 失败，首个差异为 C001。

向量覆盖包括 79/80、fail_cnt 2/3、设备 high 与 VIP 叠加、金额 5000/49999/50000/20000/199999/200000、hour 0/5/6/23、tier 1/2/3×夜间、refund 499/500、VIP3/4、priority/manual 优先级、华东/华南/华北/其他×员工×小时，以及 reject 夜间仍 fee=25、queue=manual。终态 gray 只出现 0/50，非 reject fee 只出现 20/25/30/35。

格式等价：JSON 接受 BOM、空白与键顺序，拒绝重复键；CSV 接受 BOM、行序与列序变化。DSL 采用向量语义比对，接受等价条件拆分与规则组织，但严格区分 bool/int/float。缺文件、整删 out、坏表头、JSON 截断、重复 JSON 键均返回退出 1 和单行合法 checks JSON。

## 作者验证

- revision：`4`。
- 指定 Python 执行 `python -X utf8 bench.py check release-policy-compose`：`verified: true`，参考解 7/7，负例 6/7 且仅跨产物项失败，退出 0。最终 stdout 原样保存于 `evaluation/check-evidence.json`。
- `/tmp/test_release-policy-compose.py`：3 轮 JSON/CSV 格式等价通过；把 reject 的 any 拆成三条规则并反转互不重叠的非 reject 分支后仍 7/7；3 组 bool/float 类型篡改、6 组敏感性、5 组容错均按预期退出 1。
- 公开 60、隐藏 300，严格输入键序列化后零重叠。独立业务函数与参考 DSL 完成 **50,000** 组随机 fuzz，**0 mismatch**；观测覆盖 3 种 action、gray {0,50}、fee {20,25,30,35}、3 种 queue。fuzz 用时约 `0.552s`。
- 真实 360 条公开+隐藏向量上的错误实现敏感性：只看 E 有 231 条不同、漏夜间费有 114 条不同、华北夜间误给 100 有 28 条不同、reject 误加夜间费有 74 条不同。
- 自测进程测得 reference 约 `0.0041s`、grade 子进程约 `0.0351s`，均远低于 5 秒。

## 难度加深与 revision 说明

revision 2 已澄清 modified/repealed 口径，但 6 字段、2 输出和较短修订链对强模型仍偏易。本次 revision 3 新增 D/E 两段正式修订、4 个新输入字段、fee_bp/queue 两个输出、8 条 A 原文台账、夜间与等级费率分支、人工/优先队列优先级、华北灰度撤销，以及从 40/160 扩至 60/300 的公开/隐藏向量。只拟合公开结果、只看末段通知或沿用旧二维 decision 均无法通过。

revision 4 只进一步澄清变更台账分类口径，不改业务规则、DSL、向量或期望状态：revision 3 真实基线得 6/7，唯一失败项为 `change_log_status`——模型将 `R_FEE_FLAT_30`（A 原文“所有非 reject 交易费率固定 30，不区分夜间或商户等级”）判为 `modified`（理由为基础值 30→25 并叠加修正），而期望 `repealed`。原定义在“固定常量被改为分条件公式”上存在解释空间，属口径歧义而非模型执行错误；revision 4 在 `prompt.md` 明确“统一固定值被分条件取值/分条件行为整体替代记 `repealed`，即使个别情形恰好等于原固定值”，其余材料保持不变。

旧 revision 1 与 revision 3 真实运行结果目录均保留且未修改：[rev1 结果](../../results/release-policy-compose/20261225T065926Z-release-policy-compose-43da6d16/)（6/7）、[rev3 结果](../../results/release-policy-compose/20261225T074751Z-release-policy-compose-d69b9074/)（6/7，仅 `change_log_status` 失败）；revision 2 的口径澄清已并入本文。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：4；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**7/7**，整题通过 `true`。
- 实际模型请求 `4` 次，工具调用 `3` 次，耗时 `24.492` 秒；开始时间（UTC）`2026-12-25T07:49:05+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `7eca37e9ba659026cc6d9817dea6e1eefb1a8c04a10688f182cb031b12c92092`。
- 共享证据目录：[results/release-policy-compose/20261225T074905Z-release-policy-compose-64c2f1a7](../../results/release-policy-compose/20261225T074905Z-release-policy-compose-64c2f1a7)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/release-policy-compose/20261225T065926Z-release-policy-compose-43da6d16`（题目 revision `1`）：状态 `completed`，评分 `6/7`。
  - `results/release-policy-compose/20261225T074751Z-release-policy-compose-d69b9074`（题目 revision `3`）：状态 `completed`，评分 `6/7`。
  - `results/release-policy-compose/20261225T074905Z-release-policy-compose-64c2f1a7`（题目 revision `4`）：状态 `completed`，评分 `7/7`。
