# 题库索引

环境演示题不计入正式题数。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。

## Atlas 正式题（10 题）

10 题各运行 5 轮，按每题当前版本的首轮计，**7/10 题通过**。合计 49 次有效运行，35 次通过，14 次正常结束后未通过验收，涉及 5 道题。多地图第 5 轮耗时 303.953 秒，单列为探索记录。题名链接到题目说明，首轮得分链接到当次结果。反例分数是仍然通过的检查数。全部轮次见[实跑记录与失误复核](../docs/atlas-trials.md)。

| 题目与证据 | 版本 | 参考解 | 反例 | 首轮得分 | 首轮秒数 | 通过 / 有效 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [巡检表单的离线升级与双版本兼容](atlas-form-bridge/) | 4 | 10/10 | 9/10 | [**7/10**](../results/atlas-form-bridge/20261225T032352Z-atlas-form-bridge-de0f95eb/result.json) | 99.640 | 3/5 |
| [展陈排版工具的条幅测量接口调整](atlas-ribbon-layout/) | 1 | 7/7 | 6/7 | [**5/7**](../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/result.json) | 22.250 | 1/5 |
| [手帐图章工坊收回烫箔配色读取器](atlas-ink-bridge/) | 1 | 7/7 | 6/7 | [**6/7**](../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/result.json) | 56.656 | 2/5 |
| [让货运开单器保留客户填写的质量单位](atlas-freight-units/) | 1 | 7/7 | 6/7 | [7/7](../results/atlas-freight-units/20261225T043921Z-atlas-freight-units-77e06df2/result.json) | 38.469 | 1/5 |
| [矢量描图器的无副作用吸附预览](atlas-sketch-undo/) | 1 | 8/8 | 7/8 | [8/8](../results/atlas-sketch-undo/20261225T044417Z-atlas-sketch-undo-661c547c/result.json) | 42.078 | 4/5 |
| [换季夜班相机纠时与承运商重报](atlas-clock-recovery/) | 4 | 9/9 | 8/9 | [9/9](../results/atlas-clock-recovery/20261225T034343Z-atlas-clock-recovery-70091870/result.json) | 148.265 | 5/5 |
| [展馆巡检车多地图恢复与盲区决策](atlas-map-stitch/) | 2 | 8/8 | 7/8 | [8/8](../results/atlas-map-stitch/20261225T025233Z-atlas-map-stitch-3f4456ee/result.json) | 222.172 | 4/4 |
| [合订潮间带电子书并迁移两台设备的重叠划线](atlas-epub-repair/) | 2 | 12/12 | 11/12 | [12/12](../results/atlas-epub-repair/20261225T030510Z-atlas-epub-repair-fb072f3a/result.json) | 195.516 | 5/5 |
| [多层原片回套与显存调度](atlas-reel-conform/) | 2 | 12/12 | 11/12 | [12/12](../results/atlas-reel-conform/20261225T025043Z-atlas-reel-conform-566e27f4/result.json) | 157.907 | 5/5 |
| [博物馆法语预约页的分表单交接](atlas-web-localization/) | 4 | 7/7 | 6/7 | [7/7](../results/atlas-web-localization/20261225T033053Z-atlas-web-localization-26beca49/result.json) | 59.110 | 5/5 |

这批原创合成任务覆盖接口升级、离线表单、时钟与对账、部分可观测规划、电子书、视频编辑计划和网页交互。所有题目均已验证参考解、指定反例和空目录。

旧版的 12 份交付均保留，其中 3 次实际耗时超过 300 秒。它们均不计入表内结果。复评方法见[版本归档](../docs/atlas-trials.md#旧版归档)。
