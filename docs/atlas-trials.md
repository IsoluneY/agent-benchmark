# Atlas 十题的基线结果与失误复核

按[题库索引](../tasks/README.md)中每题当前版本的首次运行计，**7/10 题通过**。巡检表单、条幅排版和烫箔配色均在时限内正常结束，交付物未通过全部验收。复测还发现了货运开单和描图器的回归。

这 10 题经过试跑筛选，目的是检验容易遗漏的真实工作要求。数据适合分析失误，不能用来估计模型在随机工作任务上的成功率。

## 实验条件

原版 Pi 1.5.0，Windows AMD64，Python 3.12.10，Node.js 24.24.0。目标模型为 `deepseek-v4.1-flash-1017`，实际调用服务别名 `deepseek-flash`。思考强度 `high`，每次运行最多 128 次请求、300 秒，每响应上限 65,536 token。每轮使用独立工作区，部分试跑并行。具体条件见各运行目录下的 `config.json` 与 `requests.json`。

10 题各运行 5 轮。50 次真实运行均在 300 秒内正常结束，**34/50 次通过（68%）**。16 次交付未通过独立验收，涉及 6 道题。

## 五轮复测

每题从左到右按启动时间排列，**粗体**标出正常结束后未通过的交付。分数链接到该轮评分，所在目录保留题面、轨迹、请求记录和交付物。最后两列按有效运行统计。

| 题目 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 第 5 轮 | 通过 / 有效 | 耗时范围（秒） |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| [巡检表单的离线升级与双版本兼容](../tasks/atlas-form-bridge/) | [**7/10**](../results/atlas-form-bridge/20261225T032352Z-atlas-form-bridge-de0f95eb/result.json) | [10/10](../results/atlas-form-bridge/20261225T044415Z-atlas-form-bridge-7286aa6c/result.json) | [10/10](../results/atlas-form-bridge/20261225T044418Z-atlas-form-bridge-69550bea/result.json) | [10/10](../results/atlas-form-bridge/20261225T044548Z-atlas-form-bridge-b14daa9f/result.json) | [**7/10**](../results/atlas-form-bridge/20261225T044621Z-atlas-form-bridge-ca42ecae/result.json) | 3/5 | 85.125–125.375 |
| [展陈排版工具的条幅测量接口调整](../tasks/atlas-ribbon-layout/) | [**5/7**](../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T043946Z-atlas-ribbon-layout-0a5c1c89/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T044006Z-atlas-ribbon-layout-1c427e3c/result.json) | [7/7](../results/atlas-ribbon-layout/20261225T044027Z-atlas-ribbon-layout-058721ea/result.json) | [**5/7**](../results/atlas-ribbon-layout/20261225T044100Z-atlas-ribbon-layout-700e7b67/result.json) | 1/5 | 18.109–30.968 |
| [手帐图章工坊收回烫箔配色读取器](../tasks/atlas-ink-bridge/) | [**6/7**](../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/result.json) | [7/7](../results/atlas-ink-bridge/20261225T044844Z-atlas-ink-bridge-cc92f569/result.json) | [**6/7**](../results/atlas-ink-bridge/20261225T044951Z-atlas-ink-bridge-021e7f50/result.json) | [7/7](../results/atlas-ink-bridge/20261225T045015Z-atlas-ink-bridge-bef672d5/result.json) | [**6/7**](../results/atlas-ink-bridge/20261225T045048Z-atlas-ink-bridge-ccbb9d1b/result.json) | 2/5 | 20.719–60.312 |
| [让货运开单器保留客户填写的质量单位](../tasks/atlas-freight-units/) | [7/7](../results/atlas-freight-units/20261225T043921Z-atlas-freight-units-77e06df2/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044002Z-atlas-freight-units-e3648f70/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044022Z-atlas-freight-units-d9923465/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044045Z-atlas-freight-units-0af17bb5/result.json) | [**5/7**](../results/atlas-freight-units/20261225T044109Z-atlas-freight-units-9ec6573d/result.json) | 1/5 | 18.062–38.469 |
| [矢量描图器的无副作用吸附预览](../tasks/atlas-sketch-undo/) | [8/8](../results/atlas-sketch-undo/20261225T044417Z-atlas-sketch-undo-661c547c/result.json) | [**5/8**](../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044528Z-atlas-sketch-undo-525933d5/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044610Z-atlas-sketch-undo-fab80c18/result.json) | [8/8](../results/atlas-sketch-undo/20261225T044708Z-atlas-sketch-undo-1d59d889/result.json) | 4/5 | 25.125–87.188 |
| [换季夜班相机纠时与承运商重报](../tasks/atlas-clock-recovery/) | [9/9](../results/atlas-clock-recovery/20261225T034343Z-atlas-clock-recovery-70091870/result.json) | [9/9](../results/atlas-clock-recovery/20261225T052326Z-atlas-clock-recovery-a13732f9/result.json) | [9/9](../results/atlas-clock-recovery/20261225T052636Z-atlas-clock-recovery-362bcc78/result.json) | [9/9](../results/atlas-clock-recovery/20261225T052740Z-atlas-clock-recovery-7808378c/result.json) | [9/9](../results/atlas-clock-recovery/20261225T053031Z-atlas-clock-recovery-013e8eff/result.json) | 5/5 | 148.265–190.046 |
| [剧场提示台的单次触发与排练隔离](../tasks/atlas-cue-once/) | [11/11](../results/atlas-cue-once/20261225T054436Z-atlas-cue-once-bad2111d/result.json) | [11/11](../results/atlas-cue-once/20261225T054440Z-atlas-cue-once-fe941ff7/result.json) | [**10/11**](../results/atlas-cue-once/20261225T054444Z-atlas-cue-once-c4db968c/result.json) | [**10/11**](../results/atlas-cue-once/20261225T054448Z-atlas-cue-once-304508e4/result.json) | [11/11](../results/atlas-cue-once/20261225T054452Z-atlas-cue-once-f7879cce/result.json) | 3/5 | 41.562–46.266 |
| [合订潮间带电子书并迁移两台设备的重叠划线](../tasks/atlas-epub-repair/) | [12/12](../results/atlas-epub-repair/20261225T030510Z-atlas-epub-repair-fb072f3a/result.json) | [12/12](../results/atlas-epub-repair/20261225T052322Z-atlas-epub-repair-86d3a4bc/result.json) | [12/12](../results/atlas-epub-repair/20261225T052443Z-atlas-epub-repair-4fae4671/result.json) | [12/12](../results/atlas-epub-repair/20261225T052655Z-atlas-epub-repair-e5961c88/result.json) | [12/12](../results/atlas-epub-repair/20261225T052917Z-atlas-epub-repair-234e4797/result.json) | 5/5 | 176.391–290.921 |
| [多层原片回套与显存调度](../tasks/atlas-reel-conform/) | [12/12](../results/atlas-reel-conform/20261225T025043Z-atlas-reel-conform-566e27f4/result.json) | [12/12](../results/atlas-reel-conform/20261225T052324Z-atlas-reel-conform-9dd14b54/result.json) | [12/12](../results/atlas-reel-conform/20261225T052613Z-atlas-reel-conform-5f3dacf9/result.json) | [12/12](../results/atlas-reel-conform/20261225T052725Z-atlas-reel-conform-4700e6dc/result.json) | [12/12](../results/atlas-reel-conform/20261225T053023Z-atlas-reel-conform-074de035/result.json) | 5/5 | 157.907–187.312 |
| [博物馆法语预约页的分表单交接](../tasks/atlas-web-localization/) | [7/7](../results/atlas-web-localization/20261225T033053Z-atlas-web-localization-26beca49/result.json) | [7/7](../results/atlas-web-localization/20261225T052329Z-atlas-web-localization-ec613655/result.json) | [7/7](../results/atlas-web-localization/20261225T053035Z-atlas-web-localization-5abb63c8/result.json) | [7/7](../results/atlas-web-localization/20261225T053048Z-atlas-web-localization-57109303/result.json) | [7/7](../results/atlas-web-localization/20261225T053146Z-atlas-web-localization-a71f6775/result.json) | 5/5 | 59.110–85.250 |

相机纠时、电子书、原片回套和法语预约页五轮全部通过。其余六题均出现过至少一次正常交付后的验收错误。条幅排版与货运开单各有四轮未通过。

## 六个能直接复现的问题

| 任务 | 原有工作流程中实际发生的错误 | 核验方法 |
| --- | --- | --- |
| [巡检表单](../tasks/atlas-form-bridge/) | 用户把结论清空，旧别名中的 hold 又出现在表单上。 | 只改取值策略，先从 7/10 升至 9/10，再修离线覆盖项恢复 10/10。 |
| [条幅排版](../tasks/atlas-ribbon-layout/) | 配料台把新对象当数组解构，旧终端收到不兼容的数据。 | 单补配料得 6/7，再修卡带得 7/7，另核对 84 组物料。 |
| [烫箔配色](../tasks/atlas-ink-bridge/) | 试印通过，旧配色册却把 foil 识别为未知材料。 | 让恢复入口重新连接内部读取器，核对原来的铜色和压力 85。 |
| [货运开单](../tasks/atlas-freight-units/) | 1.2kg 的原有打印栏应该是 1200，实际出现 `[object Object]`，导入列也由数字变成对象。 | 只补列注册得 6/7，再补纸单注册恢复 7/7。 |
| [描图器](../tasks/atlas-sketch-undo/) | 历史游标前进，坐标却不动。切割机输出 M2,6，正确应为 M4,8。 | 分别修宏回放和出片入口，副本从 5/8 恢复 8/8。 |
| [剧场提示台](../tasks/atlas-cue-once/) | 开场自检成功，未绑定设备的灯控器却收到了错误的接收者，无法调用默认灯带。 | 第 3、4 轮仅修正函数调用方式后，分别从 10/11 恢复到 11/11，并通过 12 个交叉用例。 |

同一份交付在不同检查上失分，有时仅对应一次漏改。临时修复和额外样例均只作归因，不替换交付物，不计为新的模型运行。

## 复评方法

安装[项目依赖](../README.md#安装与环境检查)后，在仓库根目录执行以下命令。离线检查和复评无需 API Key。

~~~sh
python -X utf8 bench.py check atlas-form-bridge
python -X utf8 bench.py grade atlas-form-bridge --workspace results/atlas-form-bridge/20261225T032352Z-atlas-form-bridge-de0f95eb/workspace
python -X utf8 bench.py summary
~~~

第一条命令验证参考解 10/10、反例 9/10。第二条原样复评首轮交付，预期得 7/10，退出码为 1。第三条按[统计口径](../results/README.md#统计口径)汇总仓库，查看本组时取 `task` 以 `atlas-` 开头的记录。

相机纠时、电子书、原片回套和法语预约页的第 2 至 5 轮使用[提交 0990c9a](https://github.com/IsoluneY/agent-benchmark/commit/0990c9aedd977bfd6a69c0f7cee71a17f3f5ff87)。剧场提示台的第二版五轮使用[提交 cbdcc76](https://github.com/IsoluneY/agent-benchmark/commit/cbdcc76dac8ea6f98c8f11d98c02a548ce7aea69)。其余运行保留开发时的工作区状态。`task_sha256` 包括作者说明，补写验证记录会改变摘要，作者说明不进入模型工作区。

## 旧版归档

保留 16 份旧版运行记录。第 2 版相机纠时、第 2 版预约页、第 3 版巡检表单用时超过 300 秒，单列为探索记录。其余 13 份为已替换的旧版，均不进入当前成绩。提示台第一版漏测了普通函数的接收者。第二版明确约定并重跑五轮，第一版的历史分数保持原样。

| 旧版 | 可检出的公开提交 | 对应题目 |
| --- | --- | --- |
| 1 | [756a646eca](https://github.com/IsoluneY/agent-benchmark/commit/756a646eca3c694332d604197075413690113fac) | 相机纠时、电子书、巡检表单、原片回套、预约页 |
| 2 | [bd36167157](https://github.com/IsoluneY/agent-benchmark/commit/bd36167157a829bfee8904c954472824289e07a6) | 相机纠时、巡检表单、预约页 |
| 3 | [f6278c625f](https://github.com/IsoluneY/agent-benchmark/commit/f6278c625f48f6d46fb5ef080a19807873af8b69) | 相机纠时、巡检表单、预约页 |
| 1 | [1565d22889](https://github.com/IsoluneY/agent-benchmark/commit/1565d228897ae8ce8b22097223e418005210ef68) | 剧场提示台 |

在独立目录检出对应提交，按该提交中 `tasks/<题目ID>/README.md` 的命令复评。例如，复查第 2 版预约页可先运行 `git worktree add --detach ../atlas-v2 bd36167157`。
