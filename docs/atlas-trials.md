# Atlas 十题的基线结果与失误复核

按[题库索引](../tasks/README.md)中每题当前版本的首次运行计，**7/10 题通过**。巡检表单、条幅排版和烫箔配色均在时限内正常结束，交付物未通过全部验收。复测还发现了货运开单和描图器的回归。

这 10 题经过试跑筛选，目的是检验容易遗漏的真实工作要求。数据适合分析失误，不能用来估计模型在随机工作任务上的成功率。

## 实验条件

原版 Pi 1.5.0，Windows AMD64，Python 3.12.10，Node.js 24.24.0。目标模型为 `deepseek-v4.1-flash-1017`，实际调用服务别名 `deepseek-flash`。思考强度 `high`，每次运行最多 128 次请求、300 秒，每响应上限 65,536 token。每轮使用独立工作区，部分试跑并行。具体条件见各运行目录下的 `config.json` 与 `requests.json`。

当前版本共 30 次运行，均正常结束，最长 222.172 秒。逐次累加有 16/30 次通过，其中五道复测题通过 11/25 次，另外五题首轮全部通过。复测题在逐次统计中的权重更高，按题比较请使用首轮结果。

## 五轮复测

下表从左到右按各题开跑时间排序，**粗体**标出未通过的交付物。每个分数链接到该次评分，所在目录还保存题面、模型轨迹、调用记录和原始交付物。

| 题目 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 第 5 轮 | 通过轮数 | 耗时范围（秒） |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| [巡检表单的离线升级与双版本兼容](../tasks/atlas-form-bridge/README.md) | [**7/10**](../results/atlas-form-bridge/20261225T032352Z-atlas-form-bridge-de0f95eb/result.json) | [10/10](../results/atlas-form-bridge/20261225T044415Z-atlas-form-bridge-7286aa6c/result.json) | [10/10](../results/atlas-form-bridge/20261225T044418Z-atlas-form-bridge-69550bea/result.json) | [10/10](../results/atlas-form-bridge/20261225T044548Z-atlas-form-bridge-b14daa9f/result.json) | [**7/10**](../results/atlas-form-bridge/20261225T044621Z-atlas-form-bridge-ca42ecae/result.json) | 3/5 | 85.125–125.375 |
| [展陈排版工具的条幅测量接口调整](../tasks/atlas-ribbon-layout/README.md) | [**5/7**](../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T043946Z-atlas-ribbon-layout-0a5c1c89/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T044006Z-atlas-ribbon-layout-1c427e3c/result.json) | [7/7](../results/atlas-ribbon-layout/20261225T044027Z-atlas-ribbon-layout-058721ea/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T044100Z-atlas-ribbon-layout-700e7b67/result.json) | 1/5 | 18.109–30.968 |
| [手帐图章工坊收回烫箔配色读取器](../tasks/atlas-ink-bridge/README.md) | [**6/7**](../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/result.json) | [7/7](../results/atlas-ink-bridge/20261225T044844Z-atlas-ink-bridge-cc92f569/result.json) | [**6/7**](../results/atlas-ink-bridge/20261225T044951Z-atlas-ink-bridge-021e7f50/result.json) | [7/7](../results/atlas-ink-bridge/20261225T045015Z-atlas-ink-bridge-bef672d5/result.json) | [**6/7**](../results/atlas-ink-bridge/20261225T045048Z-atlas-ink-bridge-ccbb9d1b/result.json) | 2/5 | 20.719–60.312 |
| [让货运开单器保留客户填写的质量单位](../tasks/atlas-freight-units/README.md) | [7/7](../results/atlas-freight-units/20261225T043921Z-atlas-freight-units-77e06df2/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044002Z-atlas-freight-units-e3648f70/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044022Z-atlas-freight-units-d9923465/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044045Z-atlas-freight-units-0af17bb5/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044109Z-atlas-freight-units-9ec6573d/result.json) | 1/5 | 18.062–38.469 |
| [矢量描图器的无副作用吸附预览](../tasks/atlas-sketch-undo/README.md) | [8/8](../results/atlas-sketch-undo/20261225T044417Z-atlas-sketch-undo-661c547c/result.json) | [**5/8**](../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044528Z-atlas-sketch-undo-525933d5/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044610Z-atlas-sketch-undo-fab80c18/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044708Z-atlas-sketch-undo-1d59d889/result.json) | 4/5 | 25.125–87.188 |

## 五个能直接复现的问题

| 任务 | 原有工作流程中实际发生的错误 | 核验方法 |
| --- | --- | --- |
| [巡检表单](../tasks/atlas-form-bridge/) | 用户把结论清空，旧别名中的 hold 又出现在表单上。 | 只改取值策略，先从 7/10 升至 9/10，再修离线覆盖项恢复 10/10。 |
| [条幅排版](../tasks/atlas-ribbon-layout/) | 配料台把新对象当数组解构，旧终端收到不兼容的数据。 | 单补配料得 6/7，再修卡带得 7/7，另核对 84 组物料。 |
| [烫箔配色](../tasks/atlas-ink-bridge/) | 试印通过，旧配色册却把 foil 识别为未知材料。 | 让恢复入口重新连接内部读取器，核对原来的铜色和压力 85。 |
| [货运开单](../tasks/atlas-freight-units/) | 1.2kg 的原有打印栏应该是 1200，实际出现 `[object Object]`，导入列也由数字变成对象。 | 只补列注册得 6/7，再补纸单注册恢复 7/7。 |
| [描图器](../tasks/atlas-sketch-undo/) | 历史游标前进，坐标却不动。切割机输出 M2,6，正确应为 M4,8。 | 分别修宏回放和出片入口，副本从 5/8 恢复 8/8。 |

同一份交付在不同检查上失分，有时仅对应一次漏改。临时修复和额外样例均只作归因，不替换交付物，不计为新的模型运行。

## 复评方法

安装[项目依赖](../README.md#安装与环境检查)后，在仓库根目录执行以下命令。离线检查和复评无需 API Key。

~~~sh
python -X utf8 bench.py check atlas-form-bridge
python -X utf8 bench.py grade atlas-form-bridge --workspace results/atlas-form-bridge/20261225T032352Z-atlas-form-bridge-de0f95eb/workspace
python -X utf8 bench.py summary
~~~

第一条命令验证参考解 10/10、反例 9/10。第二条原样复评首轮交付，预期得 7/10，退出码为 1。第三条按[统计口径](../results/README.md#统计口径)汇总仓库，查看本组时取 `task` 以 `atlas-` 开头的记录。

`config.json` 中的 `revision.commit` 是运行当时的本地开发提交，`working_tree_changed` 为真。发布时保留了这些原始字段。`task_sha256` 还包含作者说明，补写试跑记录会改变摘要。巡检表单五轮中该摘要的差异只来自 README。模型只能看到题面和初始输入。复评请使用本分支相应版本，核对题面、输入、验收项和归档评分。

## 旧版归档

以下 12 份结果均使用各自版本的评分器复评。第 2 版相机纠时、第 2 版预约页、第 3 版巡检表单用时超过 300 秒，单列为探索记录。其余 9 份是已替换的旧版。两类均不进入当前成绩。

| 旧版 | 可检出的公开提交 | 对应题目 |
| --- | --- | --- |
| 1 | [756a646eca](https://github.com/IsoluneY/agent-benchmark/commit/756a646eca3c694332d604197075413690113fac) | 相机纠时、电子书、巡检表单、多地图、原片回套、预约页 |
| 2 | [bd36167157](https://github.com/IsoluneY/agent-benchmark/commit/bd36167157a829bfee8904c954472824289e07a6) | 相机纠时、巡检表单、预约页 |
| 3 | [f6278c625f](https://github.com/IsoluneY/agent-benchmark/commit/f6278c625f48f6d46fb5ef080a19807873af8b69) | 相机纠时、巡检表单、预约页 |

在独立目录检出对应提交，按该提交中 `tasks/<题目ID>/README.md` 的命令复评。例如，复查第 2 版预约页可先运行 `git worktree add --detach ../atlas-v2 bd36167157`。
