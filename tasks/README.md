# 题库索引

目前提供 1 道环境演示题，以及 members/wenbo 分支提交的 10 道正式题（见下表与后文）。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。

## members/wenbo 个人题目（10 道）

题目共同设计特征：三份带 `【正式修订】` 标记的通知对旧规则做部分覆盖（未推翻的旧条款继续有效），通知括号换算注解内含需按客观定律自行纠正的事实错误，并附前人按旧口径制作的半成品现场。各题 check 结果与真实基线证据均来自实际运行。

| 题目 ID | 方向与目标 | revision | check（参考解 / 反例） | 真实基线状态与评分 | 共享结果目录 |
| --- | --- | --- | --- | --- | --- |
| [rebate-settlement-close](./rebate-settlement-close) | 季度渠道返利清算：声明式规则 DSL、公开重算与隐藏经销商变体泛化 | 2 | 9/9 / 6/9（已拒绝） | `completed`，9/9（全过） | [results/rebate-settlement-close/20261225T074708Z-rebate-settlement-close-1cb8437d](../results/rebate-settlement-close/20261225T074708Z-rebate-settlement-close-1cb8437d) |
| [arr-bridge-reconciliation](./arr-bridge-reconciliation) | SaaS 收入桥接事件溯源重放：幂等去重、full/partial 撤回与集团对冲 | 2 | 8/8 / 2/8（已拒绝） | `completed`，8/8（全过） | [results/arr-bridge-reconciliation/20261225T074708Z-arr-bridge-reconciliation-26b6bd99](../results/arr-bridge-reconciliation/20261225T074708Z-arr-bridge-reconciliation-26b6bd99) |
| [lesson-refund-audit](./lesson-refund-audit) | 教培消课与退费审计：声明式 DSL、公开一致性、隐藏学员变体泛化 | 2 | 9/9 / 4/9（已拒绝） | `completed`，9/9（全过） | [results/lesson-refund-audit/20261225T074708Z-lesson-refund-audit-3b293cf2](../results/lesson-refund-audit/20261225T074708Z-lesson-refund-audit-3b293cf2) |
| [session-attribution-audit](./session-attribution-audit) | 会话切割与归因审计：声明式 DSL、UTC 边界与隐藏账号变体泛化 | 2 | 9/9 / 4/9（已拒绝） | `completed`，9/9（全过） | [results/session-attribution-audit/20261225T074717Z-session-attribution-audit-4dd833b7](../results/session-attribution-audit/20261225T074717Z-session-attribution-audit-4dd833b7) |
| [wave-dispatch-cutoff](./wave-dispatch-cutoff) | 仓库波次开通与冷链排程：开通集合 + 最小费用流全局成本最优、UTC 截单换算 | 2 | 7/7 / 6/7（已拒绝） | `completed`，7/7（全过） | [results/wave-dispatch-cutoff/20261225T074721Z-wave-dispatch-cutoff-e916f52a](../results/wave-dispatch-cutoff/20261225T074721Z-wave-dispatch-cutoff-e916f52a) |
| [overtime-roster-audit](./overtime-roster-audit) | 跨零点工时核算与最小成本补班全局优化：技能/可用性/周工时/休息约束 | 2 | 9/9 / 8/9（已拒绝） | `completed`，9/9（全过） | [results/overtime-roster-audit/20261225T074724Z-overtime-roster-audit-bb3c597d](../results/overtime-roster-audit/20261225T074724Z-overtime-roster-audit-bb3c597d) |
| [contract-compliance-screen](./contract-compliance-screen) | 采购合同版本链审查：截止日版本重放、特批豁免/撤销与放行清单联动 | 2 | 9/9 / 4/9（已拒绝） | `completed`，9/9（全过） | [results/contract-compliance-screen/20261225T074738Z-contract-compliance-screen-f15eb16b](../results/contract-compliance-screen/20261225T074738Z-contract-compliance-screen-f15eb16b) |
| [incident-timeline-reconstruct](./incident-timeline-reconstruct) | 多主机时钟偏移对齐与故障时间线复盘：下中位数偏移、维护分级过滤与根因窗口 | 2 | 9/9 / 4/9（已拒绝） | `completed`，9/9（全过） | [results/incident-timeline-reconstruct/20261225T074742Z-incident-timeline-reconstruct-06c51ab3](../results/incident-timeline-reconstruct/20261225T074742Z-incident-timeline-reconstruct-06c51ab3) |
| [release-policy-compose](./release-policy-compose) | 五段修订风控与灰度 DSL：10 字段 4 输出策略、公开/隐藏向量与变更台账 | 4 | 7/7 / 6/7（已拒绝） | `completed`，7/7（全过） | [results/release-policy-compose/20261225T074905Z-release-policy-compose-64c2f1a7](../results/release-policy-compose/20261225T074905Z-release-policy-compose-64c2f1a7) |
| [vendor-award-evaluation](./vendor-award-evaluation) | 多标段供应商组合授标全局优化：Decimal 评标、关联回避、全局产能约束 | 2 | 8/8 / 7/8（已拒绝） | `completed`，8/8（全过） | [results/vendor-award-evaluation/20261225T074751Z-vendor-award-evaluation-c409acce](../results/vendor-award-evaluation/20261225T074751Z-vendor-award-evaluation-c409acce) |
