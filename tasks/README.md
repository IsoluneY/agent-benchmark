# 题库索引

目前提供 1 道环境演示题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
<!-- WUTIAN_TASKS_START -->
## 吴阗个人题目（10道）

题目与验收验证状态来自 [实际检查记录](../docs/members/wutian/verification.json)。真实模型成绩仅统计证据一致的导出live记录，参考解和模拟接口不算模型成绩。

基线尝试：0/10题、0次；核验为live：0/10题、0次；导出且证据一致：0/10题、0次。
有效导出中completed：0次；全项通过：0次（涉及0/10题）；分项累计：0/0（0次有效导出评分，含未完成运行的已保存评分；多次尝试全部计入）。
live核验仅检查已保存配置与评分的一致性；completed表示流程完成，全项通过还要求评分全部通过。

| 题目ID / revision | 目标能力 | 参考解 / 关键反例 | Pi/DeepSeek 基线 |
|---|---|---|---|
| [wt-expense-policy](./wt-expense-policy) / 2 | 报销去重、汇率与分日额度 | 5/5 / 3/5（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-sla-credit](./wt-sla-credit) / 2 | 故障区间并集、维护豁免与赔付 | 5/5 / 3/5（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-dependency-upgrade](./wt-dependency-upgrade) / 1 | 生产依赖可达性与最小安全版本 | 4/4 / 3/4（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-redaction-plan](./wt-redaction-plan) / 1 | 目的限定同意与强制脱敏优先级 | 5/5 / 3/5（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-licensed-dispatch](./wt-licensed-dispatch) / 1 | 技能、执照与全局成本派单 | 5/5 / 3/5（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-time-window-route](./wt-time-window-route) / 1 | 有向路网、取件时间窗与合法等待 | 4/4 / 3/4（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-pump-schedule](./wt-pump-schedule) / 1 | 分时电价、启泵费用与峰值库存 | 5/5 / 4/5（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-atomic-ledger](./wt-atomic-ledger) / 3 | 幂等投递与原子转账 | 6/6 / 5/6（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-deployment-rollback](./wt-deployment-rollback) / 2 | 依赖校验与部署事务整体回滚 | 4/4 / 3/4（关键反例已拒绝） | 尚无基线尝试记录 |
| [wt-cdc-snapshot](./wt-cdc-snapshot) / 1 | 乱序变更、版本仲裁与删除墓碑 | 5/5 / 2/5（关键反例已拒绝） | 尚无基线尝试记录 |

核算、边界与格式等价检查详见各题 README。个人范围和来源映射见 [个人材料](../docs/members/wutian/README.md)。
<!-- WUTIAN_TASKS_END -->
