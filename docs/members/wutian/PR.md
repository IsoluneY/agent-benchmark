# 吴阗个人10题

成员：吴阗（241880362）；个人分支：`members/wutian`。

新增10道原创合成业务任务，按小组原生接口完成输入、可计算参考解、独立评分器、关键反例及回归检查。材料改编自此前本地候选池，AI辅助过程和旧预实验范围在逐题README中披露。

## 逐题结果

| ID / revision | 目标 / 交付物 | check：参考 / 反例 | live结果及共享证据 |
|---|---|---|---|
| `wt-expense-policy` / 2 | 报销去重、汇率与分日额度；CSV明细与JSON汇总 | 5/5 / 3/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T050854Z-wt-expense-policy-dff7807d](../../../results/wt-expense-policy/20261207T050854Z-wt-expense-policy-dff7807d) |
| `wt-sla-credit` / 2 | 故障区间并集、维护豁免与赔付；SLA审计JSON | 5/5 / 3/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T050909Z-wt-sla-credit-0a2e32a8](../../../results/wt-sla-credit/20261207T050909Z-wt-sla-credit-0a2e32a8) |
| `wt-dependency-upgrade` / 1 | 生产依赖可达性与最小安全版本；JSON升级清单 | 4/4 / 3/4（关键反例已拒绝） | 第1次：completed，4/4；live已核验；已导出；[20261207T050919Z-wt-dependency-upgrade-49ec784d](../../../results/wt-dependency-upgrade/20261207T050919Z-wt-dependency-upgrade-49ec784d) |
| `wt-redaction-plan` / 1 | 目的限定同意与强制脱敏优先级；JSON字段清单 | 5/5 / 3/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T050929Z-wt-redaction-plan-381d3610](../../../results/wt-redaction-plan/20261207T050929Z-wt-redaction-plan-381d3610) |
| `wt-licensed-dispatch` / 1 | 技能、执照与全局成本派单；派单 CSV 与成本汇总 JSON | 5/5 / 3/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T050943Z-wt-licensed-dispatch-b5633a5d](../../../results/wt-licensed-dispatch/20261207T050943Z-wt-licensed-dispatch-b5633a5d) |
| `wt-time-window-route` / 1 | 有向路网、取件时间窗与合法等待；路线与可执行服务时刻 JSON | 4/4 / 3/4（关键反例已拒绝） | 第1次：completed，4/4；live已核验；已导出；[20261207T050958Z-wt-time-window-route-7657f0be](../../../results/wt-time-window-route/20261207T050958Z-wt-time-window-route-7657f0be) |
| `wt-pump-schedule` / 1 | 分时电价、启泵费用与峰值库存；六时段抽水 CSV 与成本 JSON | 5/5 / 4/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T051032Z-wt-pump-schedule-bdc98f95](../../../results/wt-pump-schedule/20261207T051032Z-wt-pump-schedule-bdc98f95) |
| `wt-atomic-ledger` / 3 | 幂等投递与原子转账；余额 CSV 与事件审计 JSON | 6/6 / 5/6（关键反例已拒绝） | 第1次：completed，6/6；live已核验；已导出；[20261207T051044Z-wt-atomic-ledger-68ad31aa](../../../results/wt-atomic-ledger/20261207T051044Z-wt-atomic-ledger-68ad31aa) |
| `wt-deployment-rollback` / 2 | 依赖校验与部署事务整体回滚；服务版本 CSV 与事务审计 JSON | 4/4 / 3/4（关键反例已拒绝） | 第1次：completed，4/4；live已核验；已导出；[20261207T051056Z-wt-deployment-rollback-f174ec25](../../../results/wt-deployment-rollback/20261207T051056Z-wt-deployment-rollback-f174ec25) |
| `wt-cdc-snapshot` / 1 | 乱序变更、版本仲裁与删除墓碑；活动快照 CSV 与墓碑审计 JSON | 5/5 / 2/5（关键反例已拒绝） | 第1次：completed，5/5；live已核验；已导出；[20261207T051105Z-wt-cdc-snapshot-b045c6b9](../../../results/wt-cdc-snapshot/20261207T051105Z-wt-cdc-snapshot-b045c6b9) |

## 运行与验证

- `python -X utf8 tools/wutian_verify.py`：10题参考全通过、关键反例均被拒绝。
- `python -X utf8 -m unittest discover -s tests`：详细运行结果见个人目录的 `test-results.json`。
- `python -X utf8 tools/wutian_baseline.py`：原版Pi与共享DeepSeek配置，正常模型失败保留，不自动重试挑选。
- `python -X utf8 tools/wutian_package.py`：打包可独立运行的框架与个人题目。

基线尝试：10/10题、10次；核验为live：10/10题、10次；导出且证据一致：10/10题、10次。
有效导出中completed：10次；全项通过：10次（涉及10/10题）；分项累计：48/48（10次有效导出评分，含未完成运行的已保存评分；多次尝试全部计入）。
live核验仅检查已保存配置与评分的一致性；completed表示流程完成，全项通过还要求评分全部通过。

保持统一Pi/模型/预算配置，未改动其他成员题目。旧Codex预实验不作为本批正式结果。

## 合并前状态

- [x] 10题输入、题面、参考解、反例和独立验收接口齐全。
- [x] 实际check及分项评分可复核。
- [x] 每题真实尝试及共享证据齐全，完成与通过状态详见表格。
- [ ] 成员最终人工复核与小组PR审核。
