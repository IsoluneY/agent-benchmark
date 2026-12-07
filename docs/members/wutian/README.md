# 吴阗：个人 10 题提交材料

成员：吴阗（241880362）；本地个人分支：`members/wutian`。本目录仅整理本人负责的10题，供合入小组的50题集合。

## 来源和范围

10题从此前本地新编的 EvidenceFlow 候选池中选择并适配，输入为虚构合成业务资料。适配工作采用 AI 辅助，包括题面、产物接口、参考计算、独立验收、反例与回归测试；成员应对最终提交作核验。早期50题的 Codex 工具辅助预实验与本仓库的 Pi/DeepSeek 基线不同，其成绩不移入小组正式实验。

该贡献以小组仓库 `main` 的 `01c143b12db8b3e66d5f2149c2e37231bb272482` 为起点，遵循 `CONTRIBUTING.md`。不更改统一模型、工具或运行预算。

## 个人题目

| ID | 工作内容 | 原候选 |
|---|---|---|
| `wt-expense-policy` | 跨币种、去重与每日额度报销审核 | EF06 |
| `wt-sla-credit` | 合并故障时段与维护豁免后的SLA赔付 | EF08 |
| `wt-dependency-upgrade` | 生产依赖可达性与最小安全版本计划 | EF12 |
| `wt-redaction-plan` | 目的限定同意与强制脱敏计划 | EF15 |
| `wt-licensed-dispatch` | 技能、执照与成本约束维修派单 | EF18 |
| `wt-time-window-route` | 有向路网、取件窗口与合法等待 | EF21 |
| `wt-pump-schedule` | 分时电价、启泵费与水箱安全库存 | EF31 |
| `wt-atomic-ledger` | 乱序、幂等投递与原子转账 | EF35 |
| `wt-deployment-rollback` | 依赖校验及部署事务整体回滚 | EF40 |
| `wt-cdc-snapshot` | 乱序CDC变更与删除墓碑快照 | EF43 |

每题均使用仓库原生布局：`prompt.md`、`inputs/`、`evaluation/reference.py`、`evaluation/negative.py`、`evaluation/grade.py`。产物写入工作区 `out/`。评分器独立读取可信固定核算，不执行候选程序或导入参考实现；会接受题面允许的格式和顺序变体。

## 验证

```powershell
python -X utf8 tools/wutian_verify.py
python -X utf8 -m unittest discover -s tests
```

`verification.json` 保存真实 `bench.py check` 的每题输出与字节哈希。参考解全通过且关键反例中指定检查失败，才记为 verified。这是题目／验收验证，不能计作模型成功率。

## 真实基线

10题各完成一次实际 Pi/DeepSeek 运行：正常结束 **10/10**，整题通过 **10/10**，分项验收 **48/48**。原始结果与导出产物已全部归档，独立可信评分器复评一致。没有用参考解替换真实输出，也没有为提高成功率重跑模型。

统一配置来自 `configs/baseline.json`：原版 Pi 1.5.0、high、最多128次请求和300秒，每响应上限65536 token。配置目标为 `deepseek-v4.1-flash-1017`；实际请求与响应均只确认 `deepseek-flash` 别名，未独立确认服务端不可变快照。

本批累计 **51 次模型请求、53 次工具调用**；逐题运行耗时之和 **139.687秒**，不是账单或单次模型响应延迟。模型调用在用户已配置凭据的正常Windows账号下完成；运行账号拥有普通文件权限，不声称OS级沙箱隔离。

| 题目 | revision | 状态 / 产物评分 | 请求 | 工具 | 秒 |
|---|---:|---|---:|---:|---:|
| [wt-expense-policy](../../../results/wt-expense-policy/20261207T050854Z-wt-expense-policy-dff7807d) | 2 | completed / 5/5 | 5 | 7 | 14.063 |
| [wt-sla-credit](../../../results/wt-sla-credit/20261207T050909Z-wt-sla-credit-0a2e32a8) | 2 | completed / 5/5 | 4 | 3 | 10.015 |
| [wt-dependency-upgrade](../../../results/wt-dependency-upgrade/20261207T050919Z-wt-dependency-upgrade-49ec784d) | 1 | completed / 4/4 | 4 | 7 | 9.421 |
| [wt-redaction-plan](../../../results/wt-redaction-plan/20261207T050929Z-wt-redaction-plan-381d3610) | 1 | completed / 5/5 | 5 | 7 | 14.0 |
| [wt-licensed-dispatch](../../../results/wt-licensed-dispatch/20261207T050943Z-wt-licensed-dispatch-b5633a5d) | 1 | completed / 5/5 | 5 | 4 | 13.719 |
| [wt-time-window-route](../../../results/wt-time-window-route/20261207T050958Z-wt-time-window-route-7657f0be) | 1 | completed / 4/4 | 12 | 12 | 33.672 |
| [wt-pump-schedule](../../../results/wt-pump-schedule/20261207T051032Z-wt-pump-schedule-bdc98f95) | 1 | completed / 5/5 | 5 | 5 | 12.219 |
| [wt-atomic-ledger](../../../results/wt-atomic-ledger/20261207T051044Z-wt-atomic-ledger-68ad31aa) | 3 | completed / 6/6 | 4 | 3 | 11.187 |
| [wt-deployment-rollback](../../../results/wt-deployment-rollback/20261207T051056Z-wt-deployment-rollback-f174ec25) | 2 | completed / 4/4 | 3 | 2 | 9.453 |
| [wt-cdc-snapshot](../../../results/wt-cdc-snapshot/20261207T051105Z-wt-cdc-snapshot-b045c6b9) | 1 | completed / 5/5 | 4 | 3 | 11.938 |

### 三个实际成功案例

- 报销：实际CSV正确保留C08未批准、C09重复、C10已批准但支付0、C11舍入15分；汇总16715分，5/5。
- 配送：实际路线H-A-B-C-D-H、服务开始[3,6,10,13]、回库18、距离13，4/4；用了12次请求和12次工具调用。验收同样接受其他合法等待安排，不将代表时刻表误当唯一解。
- 账本：实际输出A75、B110、C0，总额185；拒绝e3/e7、重复e2/e3，6/6，覆盖失败转账和补款后重复投递。

这些案例的原始产物均随对应运行目录保存。本批全部通过，没有可声称的真实模型失败案例。十个固定小实例、单次Agent运行和统一工具条件不足以证明稳定泛化或题目高区分度；应与其他成员任务、不同模型及未公开变体共同分析。

完整量化记录见 [live-baseline-summary.json](live-baseline-summary.json)，[独立证据核验](live-evidence-audit.md)记录了请求、轨迹、运行时题目哈希、导出字节和独立复评。

### 复跑与归档

在新机器上按仓库README配置本机凭据后，可使用 `python -X utf8 tools/wutian_baseline.py`。已存在的运行默认跳过；需要新的明确实验时使用 `--task TASK_ID --new-attempt`，并说明原因、保留全部尝试。模型正常失败不重试选优。

每次实际调用原仓库 `baseline` 和 `export`，配置、请求、压缩轨迹、产物和评分保存于 `results/<题目ID>/<运行目录>/`。凭据不进入仓库。只重新验收可运行 `python -X utf8 bench.py grade TASK_ID --workspace results/TASK_ID/RUN_ID/workspace`，不重新调用模型。

后续只在README登记结果，会改变runner的整题哈希；本批运行时提交和审计哈希已保留。当前题面、输入和验收程序均与运行时版本相同。

## 交付与协作

`task-selection.json` 保存个人范围与来源映射；`PR.md` 是按仓库模板整理的个人PR说明。真实结果已与题目一起整理，逐题 README 和题库索引已更新。个人材料可用 `python -X utf8 tools/wutian_package.py` 打包，该包包括运行框架与10题，不包括依赖、凭据、本地缓存或未审核的原始运行目录。

所有提交主张以已保存的验证与实验记录为准；这份个人材料不代表其他四位成员的贡献，也不把本地原50题当作小组正式题库。
