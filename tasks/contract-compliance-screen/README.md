# 采购合同红线筛查与特批豁免审计

## 出题动机

法务在季度采购合同审查中经常面对“制度底稿 + 多轮正式修订通知 + 群聊提议噪音 + 前人半成品 + 供应商特批台账”并存的局面。本题为法务场景原创合成题，模拟对 36 份采购合同执行 6 类红线扫描并核对特批豁免的全流程，检验 Agent 的规则部分覆盖合并能力（A→B→C 修订链）、识别括号客观换算笔误并以主文参数重新计算的能力、信用代码 `.strip().upper()` 归一化与同名不同主体隔离意识、区间开闭与日期有效期边界处理能力，以及多产物交叉一致性维护能力。

全部制度、通知、群聊记录、供应商、信用代码、合同与特批数据均为脚本原创合成，不含任何真实企业或个人隐私数据，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 bench.py check 验证。

## 验收设计

终态核心规则（详见 `prompt.md`）：
- 规则合并：N-01（A）建立账期 `<30`、预付 `30%`、违约金旧线 `5%`、自动续约 60 天、质保 `<12` 个月基线；N-02（B）将违约金收紧至 `10%` 并新增跨境备案缺失 `block`；N-03（C）明确 60 天按小时字段核对、铁律规定 `block` 不可豁免、明确不采纳群聊中 30~45 天账期 `warning` 试点提议。全局只有 `high`、`medium`、`block` 三种 severity。
- 客观事实纠正：N-01 括号误写 30% 为 `300 bp`（应为 `"3000"`）、N-02 括号误写 10% 为 `100 bp`（应为 `"1000"`）、N-03 括号误写 60 天为 `144 小时`（应为 `"1440"`）；主计算必须使用纠正后的正确阈值。
- 特批规则：归一化信用代码 + 精确 `rule_code` 匹配，且 `valid_until_date >= sign_date`（含正好到期日）才豁免非 block 违规；`block` 恒 `waived=false`。所有违规（含已豁免）写入 `findings.csv`；`summary.json` 中 `high_count`、`medium_count`、`block_count` 只统计未豁免违规。

8 个独立检查项（每个均在独立 `try/except Exception` 中执行）：
1. `inputs_preserved`：`workspace/inputs` 的文件集合与每个文件字节和原题 `inputs/` 完全一致（拒绝符号链接与任何增删改）。
2. `fact_corrections`：`out/corrections.csv` 恰好 3 行、`ref_id` 集合为 `N-01/N-02/N-03` 且无重复，值格式为无正号无前导零整数串并与期望字符串精确相等。
3. `findings_detection`：`out/findings.csv` 列集合、主键唯一性、severity/waived 枚举合法，且 `(contract_id, rule_code, severity)` 命中集合与期望一致（含被豁免行）。
4. `waiver_rules`：逐行 `waived` 标记与期望一致（覆盖归一化、到期日相等有效、过期无效、跨 rule_code 不匹配、同名供应商隔离等边界）。
5. `block_unwaivable`（`negative_check`）：所有 `block` 行 `waived` 必须为 `"false"`，且 `summary.json` 的 `unwaivable_contract_ids` 与 block 合同集合及期望一致。
6. `summary_counts`：`out/summary.json` 精确 7 键、6 个计数严格为 JSON `int`（排除布尔与浮点），数值和列表与期望 `strict_equal`。
7. `cleared_contracts`：`out/cleared_contracts.csv` 仅 1 列、无重复主键、ID 合法且集合与期望一致（含纯无违规与被有效豁免合同）。
8. `cross_artifact_consistency`：`out/` 恰好 4 个规定文件；`summary.json` 各字段与候选自身 `findings.csv`/`cleared_contracts.csv`/`contracts.csv` 重算结果自洽；最终与期望产物一致。

反例与边界设计：
- 参考解分数：**8/8**。
- 反例 `evaluation/negative.py` 调用 `solve(workspace, waive_block=True)`，错误地允许 `block` 级违规被有效 `data_export` 特批豁免，同时同步重算 `findings.csv`、`summary.json`、`cleared_contracts.csv` 保持内部自洽，并保持 `corrections.csv` 正确。
- 实测反例分数：**3/8**；实际失败 check IDs 为 `waiver_rules`、`block_unwaivable`、`summary_counts`、`cleared_contracts`、`cross_artifact_consistency`。反例未通过的项为 `inputs_preserved`、`fact_corrections`、`findings_detection`（因为违规命中与 severity 不受豁免开关影响，体现 check 间独立）。反例中 `CT-014`、`CT-015` 的 block 被错误豁免并进入放行清单，其中 `CT-015` 是仅凭 block 特批被错误放行，稳定触发 `block_unwaivable` 失败。
- 关键边界样本（均已用脚本断言在输入中真实存在且影响输出）：5 项阈值恰好相等不违规（`CT-001`）、`penalty_cap_bp=500` 与 `999` 触发终态但不触发 A 旧 500 线、`renew_notice_hours=1200` 和 `144` 在正确阈值下违规而错用 144h 会漏报、特批到期日恰好等于签署日豁免（`CT-007`）、过期 1 天特批失效（`CT-006`）、错 rule_code 特批无效（`CT-008`）、block 持有效特批仍不豁免（`CT-014` 部分豁免与 `CT-015` 纯 block）、大小写空格/制表符混合信用代码归一豁免（`CT-015`、`CT-016`、`CT-023`、`CT-032`）、同名不同信用代码豁免隔离（`CT-017` 豁免而 `CT-018` 不豁免）、多规则同时命中（`CT-020`、`CT-034`）。
- 格式等价规则：CSV 以 `utf-8-sig` 读取兼容 BOM，用 `csv.reader(..., strict=True)` 解析并按列名映射（接受列顺序不同），按主键排序比对（接受行顺序不同，先拒绝重复主键与多余列/字段数不符）；JSON 允许任意空白与键顺序，通过 `object_pairs_hook` 拒绝重复键并递归 `strict_equal` 拒绝 `True == 1`、`1 == 1.0` 类型混同；字符串枚举值精确比较。
- 容错与输入要求：缺文件、整删 `out/`、CSV 表头错误/未闭合引号、JSON 截断等异常均被逐 check 捕获并返回 `passed: false`、整体退出码 `1`（绝不返回退出码 2）；`inputs/` 必须完全保持原样。

## 作者验证

- Revision：`1`（见 `task.json`）。
- 运行命令：在仓库根目录执行 `python -X utf8 bench.py check contract-compliance-screen`。
  - 实测结果：`verified: true`，`reference.py` 得分 `8/8`，`negative.py` 得分 `3/8`，退出码为 `0`。
  - `bench.py check` 的完整 stdout 原样保存于 `evaluation/check-evidence.json`。
- `/tmp/test_contract-compliance-screen.py` 独立验证结论（脚本保存在 `/tmp`，未留在任务目录）：
  - 格式等价：3 轮打乱 CSV 行序与列序、加 UTF-8 BOM、反转 JSON 键序并改变缩进与首尾空白后，`grade.py` 均退出码 `0` 且 8/8 通过。
  - 类型严格：将 `summary.json` 的 `total_findings` 改为布尔 `true` 或浮点，对应 check 失败且整体退出码 `1`。
  - 敏感性：分别篡改 `waived` 标记、`high_count`、删减 `cleared` 行、把纠正值改成带前导零错值、漏删一行 findings、联动开启 block 豁免共 6 组篡改，每次 `grade.py` 均退出码 `1` 且 stdout 为可解析的单行合法 checks JSON。
  - 容错性：分别模拟删除单个交付文件、删除整个 `out/`、CSV 表头写错、JSON 写半截、CSV 未闭合引号、篡改 1 字节 `inputs/` 文件，每次退出码均为 `1` 且 stdout 为合法 JSON。
  - 速度：子进程方式实测 `reference.py` 与 `grade.py` 单次运行均约 `0.02` 秒（远低于 `< 5 秒` 要求）。

<!-- LIVE_RESULTS -->
