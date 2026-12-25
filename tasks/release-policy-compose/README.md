# 活动支付风控与灰度发布声明式规则包

## 出题动机

模拟活动支付上线前风控策略与灰度分流规则的多轮评审合并场景：基础办法 A 给出 5 条带编号旧规则，随后 N-01（A）、N-02（B）、N-03（C）三份正式通知做部分覆盖（含 B 下调拦截阈值到 75 又被 C 否决恢复 80、C 新增失败次数拦截与 VIP 豁免金额上限、员工不分流等），群聊混杂大量未采纳提议与闲聊，且三份通知各有一处括号单位/数值换算错误。前人 `handoff/` 草稿按过时规则和错误括号 5000 分门槛写成，容易误导照搬者。

本题检验：多源正式通知优先级合并与部分覆盖保留、变更台账终态比对（区分 `kept`/`modified`/`repealed`）、客观单位换算纠错、把非平凡业务逻辑（action 与 gray_percent 解耦组合、严格类型比较）翻译为声明式 DSL 并保证公开自洽与隐藏泛化。所有输入与测试向量均为原创合成数据，不含任何真实私人或商业数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

交付物位于 `out/`，只接受 4 个文件：`policy.json`、`test_results.json`、`change_log.csv`、`corrections.csv`。评分器不 import `reference.py`、不执行候选脚本，而是用内置解释器运行候选 `policy.json`。共 7 个检查项：

1. `inputs_preserved`：候选 `workspace/inputs` 的文件集合与字节与题目原始 `inputs/` 完全一致。
2. `deliverable_schema`：`out/` 文件集合恰为 4 个；`policy.json` 符合严格 DSL schema（顶层/规则/decision/条件节点键集合精确、`gray_percent` 严格 int 且 `0..100`、`action` 枚举、6 个合法字段与合法算子、`in` 值为数组）；两份 CSV 表头合法；`test_results.json` 为结构合法的对象数组。
3. `policy_public_vectors`：用内置解释器在 40 个公开向量上实跑 `policy.json`，逐条与 `expected.json` 严格比对。
4. `policy_hidden_vectors`：在 `evaluation/fixtures/hidden_cases.json` 的 160 个隐藏边界交叉向量上实跑比对（隐藏输入与公开输入零重复）。
5. `change_log_status`：`change_log.csv` 恰好 5 行、`rule_id` 集合精确且无重复、`note` 非空、`status` 与期望映射完全一致。
6. `fact_corrections`：`corrections.csv` 恰好 3 行、`ref_id` 恰为 `N-01/N-02/N-03` 且无重复，`corrected_value` 字符串精确等于 `"50000"`、`"50"`、`"200000"`（拒绝前导零与正号）。
7. `cross_artifact_consistency`：`test_results.json` 的 `case_id` 集合与公开用例一致且无重复、元素结构合法，且每个 `decision` 与候选自己的 `policy.json` 在对应输入上的解释器实跑输出严格一致。

格式与等价规则：JSON 允许任意空白、缩进、BOM 与键顺序（重复 JSON 键会被拒绝）；CSV 使用 `utf-8-sig` 读取，接受行顺序与列顺序不同、BOM 差异。DSL 判定按测试向量实跑语义比对，接受任意语义等价写法（如拆分 `any` 为顺序规则、不同规则排列、利用无命中默认 `allow+0` 兜底等）。严格区分 JSON `bool`/`int`/`float` 类型（`strict_equal` 先判 `type(a) is type(b)`）。数据与向量对错误括号值（5000 分、20000 分、灰度 5）、`<=200000` 误写、VIP 豁免穿透 `fail_cnt_24h` 或 reject、员工参与灰度等陷阱均做了失败敏感性断言。

参考解得分：7/7。反例得分：6/7。反例保留完全正确的 `policy.json`、`change_log.csv` 与 `corrections.csv`，但 `test_results.json` 按旧的“VIP≥3 无条件豁免非 reject 挑战”规则计算，因此只有 `cross_artifact_consistency` 失败，其余 6 项全部通过。

## 作者验证

- revision：`2`。
- 在仓库根目录执行 `python -X utf8 bench.py check release-policy-compose`：退出码 0，`verified: true`，参考解 7/7，反例 6/7（仅 `cross_artifact_consistency` 失败）。原始 stdout 已原样保存到 `evaluation/check-evidence.json`。
- 额外验证（脚本位于 `/tmp/test_release-policy-compose.py`，未放入任务目录）：
  - 格式等价：打乱两份 CSV 行序与列序、加 UTF-8 BOM、改变 JSON 缩进/空白/键顺序，7/7 通过；另构造结构完全不同的等价 5 条规则 policy（拆分 `any`、不同分支顺序与兜底结构），公开/隐藏向量及自洽检查全部通过。
  - 类型严格：`test_results.json` 或 `policy.json` 的 `gray_percent` 改为 `true`/`false`/浮点数均判失败并退出码 1。
  - 敏感性与容错：5 处独立篡改（含改 policy 灰度值、`change_log` 状态、前导零纠错值、`test_results` 决策、`inputs/` 字节）均精确命中目标检查并退出码 1；删单文件、删整个 `out/`、CSV 表头写错、JSON 截断、重复 JSON 键均返回退出码 1 且 stdout 为合法单行 JSON。另做 50,000 组随机输入模糊测试，参考 policy 解释器输出与独立业务伪代码 100% 一致。
  - 耗时：`reference.py` 与 `grade.py` 单次运行均约 0.02 秒（远低于 5 秒上限）。
  - revision 1 已完成一次真实 Pi/DeepSeek 基线试跑（结果见下方修订说明与文末运行记录链接），revision 2 修订后重新执行 check 并复跑真实基线。

## revision 2 修订说明

- 修订原因（评分/分类口径歧义）：revision 1 真实基线运行状态为 completed、得分 6/7，唯一未通过项为 `change_log_status`——模型将 `R_STAFF_SAME_AS_USER`（A 原文“内部员工与普通用户适用完全相同的灰度规则”）判为 `repealed`，而 revision 1 期望 `modified`。复核题面发现 `modified` 原定义“规则意图保留，但触发条件或参数被改变”与 `repealed` 定义“终态不再生效或已被后续规则废止取代”在该条上存在解释空间（该条原文主张“员工与用户规则相同”，终态改为员工单独 gray=0 属于规则整体被替代而非同一规则内调参），模型答案属合理理解，属题目口径缺陷而非模型执行错误。
- 修订内容：在 `prompt.md` 中收紧状态定义——`modified` 明确限定为“规则主体保留适用、仅调数值参数或追加限制条件”（如 `R_VIP_UNCONDITIONAL`），`repealed` 明确涵盖“A 原文规则整体被废止或整体替代”（含 `R_STAFF_SAME_AS_USER`），同步更新 `reference.py` 与 `expected.json`，并将 `task.json` revision 提高为 2。其余规则、输入、DSL 与测试向量均未改动（不属于根据模型失败调整业务难度或选优，而是消除分类歧义）。
- 旧版本留档：revision 1 完整题目文件见 git 提交 `8762d79`；revision 1 真实基线结果目录保留在 `results/release-policy-compose/20261225T065926Z-release-policy-compose-43da6d16/`（6/7，未覆盖）。
- 修订后复测：重新执行 `bench.py check release-policy-compose` 通过（`verified: true`、参考解 7/7、反例 6/7 仅 `cross_artifact_consistency` 失败），并重新执行一次真实基线复测，结果见文末。
<!-- LIVE_RESULTS -->
