# 真实基线独立证据核验

审计时间（UTC）：`2026-12-07T05:26:11.465723+00:00`。这是独立 AI 证据核验及可信评分器复评，不代表成员人工审核。

10道个人题各有一次真实运行：completed 10/10，全项通过 10/10，复评 48/48。全部证据检查：通过。

| 题目 | revision | 状态 / 复评 | 请求数 | 工具调用 | 秒 | 证据 |
|---|---:|---|---:|---:|---:|---|
| `wt-expense-policy` | 2 | completed / 5/5 | 5 | 7 | 14.063 | [运行记录](../../../results/wt-expense-policy/20261207T050854Z-wt-expense-policy-dff7807d) |
| `wt-sla-credit` | 2 | completed / 5/5 | 4 | 3 | 10.015 | [运行记录](../../../results/wt-sla-credit/20261207T050909Z-wt-sla-credit-0a2e32a8) |
| `wt-dependency-upgrade` | 1 | completed / 4/4 | 4 | 7 | 9.421 | [运行记录](../../../results/wt-dependency-upgrade/20261207T050919Z-wt-dependency-upgrade-49ec784d) |
| `wt-redaction-plan` | 1 | completed / 5/5 | 5 | 7 | 14.0 | [运行记录](../../../results/wt-redaction-plan/20261207T050929Z-wt-redaction-plan-381d3610) |
| `wt-licensed-dispatch` | 1 | completed / 5/5 | 5 | 4 | 13.719 | [运行记录](../../../results/wt-licensed-dispatch/20261207T050943Z-wt-licensed-dispatch-b5633a5d) |
| `wt-time-window-route` | 1 | completed / 4/4 | 12 | 12 | 33.672 | [运行记录](../../../results/wt-time-window-route/20261207T050958Z-wt-time-window-route-7657f0be) |
| `wt-pump-schedule` | 1 | completed / 5/5 | 5 | 5 | 12.219 | [运行记录](../../../results/wt-pump-schedule/20261207T051032Z-wt-pump-schedule-bdc98f95) |
| `wt-atomic-ledger` | 3 | completed / 6/6 | 4 | 3 | 11.187 | [运行记录](../../../results/wt-atomic-ledger/20261207T051044Z-wt-atomic-ledger-68ad31aa) |
| `wt-deployment-rollback` | 2 | completed / 4/4 | 3 | 2 | 9.453 | [运行记录](../../../results/wt-deployment-rollback/20261207T051056Z-wt-deployment-rollback-f174ec25) |
| `wt-cdc-snapshot` | 1 | completed / 5/5 | 4 | 3 | 11.938 | [运行记录](../../../results/wt-cdc-snapshot/20261207T051105Z-wt-cdc-snapshot-b045c6b9) |

合计 51 次模型请求，53 次工具调用，逐题 elapsed_seconds 累计 139.687 秒；这些计数不代表费用。

检查范围：每次运行的 live 模式、题目ID、Pi版本和完整固定配置；非空且预算内的HTTP 200请求、请求及响应模型别名；一次agent_end和最终assistant stop；正值usage、无无效轨迹行、轨迹统计重算；清洁退出、未省略产物；manifest/raw/export结果一致；导出工作区由该题可信grade.py独立复评，并与保存评分逐项一致。

核对 116 个导出文件：工作区产物保持字节一致，记录文件只允许预期的用户主目录替换，轨迹按gzip解压后比较。记录了每个文件的SHA-256。导出内容凭据形状扫描命中 0 个文件；未读取凭据文件或凭据环境值。

调用证据中的实际请求/响应模型均为 `deepseek-flash` 别名。配置目标为 `deepseek-v4.1-flash-1017`，但证据没有提供可独立确认的不可变服务端快照版本。

全部10题的运行时task_sha256与审计时整题哈希一致。该核对发生在作者README更新前；后续仅改文档也会改变runner的整题哈希。逐题核对值保存在JSON，不能用之后的文档哈希倒推运行时内容。

usage仅汇总保存的assistant消息计数，不是账单；reasoning作为独立字段记录，不再重复加入totalTokens。

| usage字段 | 合计 |
|---|---:|
| `input` | 31981 |
| `output` | 15289 |
| `cacheRead` | 150656 |
| `cacheWrite` | 0 |
| `reasoning` | 4554 |
| `totalTokens` | 197926 |

本次审计未调用模型、未重新运行基线、未执行候选程序；只执行了各题仓库内的可信评分器。完整检查项、轨迹计数及逐文件哈希见 [JSON报告](./live-evidence-audit.json)。
