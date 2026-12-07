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

统一配置来自 `configs/baseline.json`：原版 Pi 1.5.0，目标模型 DeepSeek-V4.1-Flash-1017，官方调用别名 `deepseek-flash`，high，最多128次请求和300秒。别名的服务端实际快照可能变化，记录调用日期与实际请求证据。

此前已完成题目和离线验证；成员现已授权启动真实基线。启动前检查显示本机保存凭据及 `DEEPSEEK_API_KEY` 均未配置，因此尚未发出真实请求，当前不报告模型成功率。请在个人终端配置，凭据不进入仓库：

```powershell
python -X utf8 bench.py auth set
python -X utf8 tools/wutian_baseline.py
```

第二条命令为每题实际调用原仓库 `baseline` 和 `export`，将每次运行的配置、状态、评分、请求记录、压缩轨迹与工作区导出到 `results/<题目ID>/<运行目录>/`，并在 `baseline-runs.json` 登记。正常模型失败会保留并继续其他题；工程或接口故障会保留后暂停，避免重复消耗或自动挑选成功。连初始化配置都未建立的入口失败也会登记，但不会算作有效 live 模型试跑。显式复测使用 `--task TASK_ID --new-attempt` 并在修订记录写明原因。未生成 `baseline-runs.json` 表示这套10题尚无该入口登记的真实实验。

结果汇总核对实际 `config.json` 的 live 模式与题号，并比较登记、运行结果和导出分项评分；分别报告尝试、有效 live、导出、正常结束及整题通过数量。LaTeX 稿也从这些证据更新，避免在试跑后继续显示过时的“稍后补跑”或将一次失败尝试误记为成功。

## 交付与协作

`task-selection.json` 保存个人范围与来源映射；`PR.md` 是按仓库模板整理的个人PR说明。完成真实基线后将结果与题目一起提交，更新逐题 README 和题库索引。个人材料可用 `python -X utf8 tools/wutian_package.py` 打包，该包包括运行框架与10题，不包括依赖、凭据、本地缓存或未审核的原始运行目录。

所有提交主张以已保存的验证与实验记录为准；这份个人材料不代表其他四位成员的贡献，也不把本地原50题当作小组正式题库。
