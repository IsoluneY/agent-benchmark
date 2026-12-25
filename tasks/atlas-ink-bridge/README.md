# 手帐图章的烫箔配色读取器

## 出题动机

将配色读取器从插件工具目录收回到内部模块时，工作台上的显式调用很好定位。以往展会留下的色卡通过材料名找到对应工具。如果内部装载时仍只扫描对外目录，旧色卡会丢失对应的读取入口。这个问题对普通试印没有影响，只有恢复包含烫箔记录的旧色卡时才表现出来。任务、所有项目代码和色卡样例均为原创合成材料。

## 验收设计

[参考解](evaluation/reference.py)迁移烫箔专用的语法、色号表和读取函数，改变工作台的导入路径，为工坊内部的操作目录补上读取器，插件不再接触它。公开目录的其他读写器继续工作。

[评分器](evaluation/grade.py)用七个独立的 QuickJS WASM 环境调用交付后的接口。检查内部读取的正确性和异常、旧导出是否收回、试印、历史色卡、其他材料和工单。调用时从交付代码读取模块，在隔离环境中与手算样例比对。允许不同目录组织和内部接入方式。工作环境沿用根说明的 Node 与 pnpm 安装要求。

## 版本 1 验证

`python -X utf8 bench.py check atlas-ink-bridge` 的参考解通过 7 项，反例通过 6 项。反例只遗漏工坊内部的色卡接入，因而 `restore` 失败。即使插件目录已经不提供 `loadFoil`，带有材料类型 foil 的旧色卡仍需由工坊成功读取。

### 额外复核

参考解和反例均通过 `node inputs/selftest.mjs`。改在色卡读取入口按材料选择内部读取器，得分仍为 7/7。将读取器重新导出时，仅 `public` 失败，表明公开接口是否收回与旧色卡能否恢复是分开的两项要求。

## 五轮真实基线

使用原版 Pi 1.5.0 与 DeepSeek，五轮均在 300 秒内正常结束。下表链接到每轮的原始评分、实际交付及压缩轨迹。五份交付在 QuickJS WASM 中重新验收，分数与归档相符。

| 轮次与运行记录 | 用时（秒） | 得分 | 失分项 | 交付源码 | 轨迹 |
| --- | ---: | ---: | --- | --- | --- |
| [第 1 轮](../../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/result.json) | 56.656 | 6/7 | `restore` | [源码](../../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ink-bridge/20261225T044743Z-atlas-ink-bridge-5823e625/trace.jsonl.gz) |
| [第 2 轮](../../results/atlas-ink-bridge/20261225T044844Z-atlas-ink-bridge-cc92f569/result.json) | 60.312 | 7/7 | 无 | [源码](../../results/atlas-ink-bridge/20261225T044844Z-atlas-ink-bridge-cc92f569/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ink-bridge/20261225T044844Z-atlas-ink-bridge-cc92f569/trace.jsonl.gz) |
| [第 3 轮](../../results/atlas-ink-bridge/20261225T044951Z-atlas-ink-bridge-021e7f50/result.json) | 22.359 | 6/7 | `restore` | [源码](../../results/atlas-ink-bridge/20261225T044951Z-atlas-ink-bridge-021e7f50/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ink-bridge/20261225T044951Z-atlas-ink-bridge-021e7f50/trace.jsonl.gz) |
| [第 4 轮](../../results/atlas-ink-bridge/20261225T045015Z-atlas-ink-bridge-bef672d5/result.json) | 30.906 | 7/7 | 无 | [源码](../../results/atlas-ink-bridge/20261225T045015Z-atlas-ink-bridge-bef672d5/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ink-bridge/20261225T045015Z-atlas-ink-bridge-bef672d5/trace.jsonl.gz) |
| [第 5 轮](../../results/atlas-ink-bridge/20261225T045048Z-atlas-ink-bridge-ccbb9d1b/result.json) | 20.719 | 6/7 | `restore` | [源码](../../results/atlas-ink-bridge/20261225T045048Z-atlas-ink-bridge-ccbb9d1b/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ink-bridge/20261225T045048Z-atlas-ink-bridge-ccbb9d1b/trace.jsonl.gz) |

五轮中 **2/5 通过全部验收**。第 1、3、5 轮都在 `restore` 失分。

### 一个色卡条目就能复现

[春季色卡](inputs/data/spring.txt)中 B3 是一张铜色烫箔样片。在隔离环境里从 `src/index.mjs` 取出 `importPage`，调用 `importPage("B3\tfoil\tB34710@85:c")`。原版会返回编号 B3、材料 foil、颜色 `#B34710`、压力 85、表面 copper。失分版本抛出 `RangeError: unknown material foil`，整册也随之无法读取。

[工具登记](inputs/src/core/tools.mjs)遍历插件目录，把每个 load 开头的名字去掉前缀，转为小写材料名。[色卡读取](inputs/src/history/read.mjs)按存档第二列选择对应的读取器。移除公开导出时，如果没有为内部读取保留通道，原来从 loadFoil 得到的 foil 入口就会消失。这里不出现完整函数名，搜索直接调用容易漏掉。

五轮的轨迹都显示 `bench OK`。第 1、3、5 轮只改动原配色模块、新内部模块和工作台试印模块，忽略了旧色卡的恢复。第 2 轮检查了随包样例，改动了 `history/read.mjs`，用内部读取器处理烫箔，再对整册执行读取和写回。第 4 轮在 `core/tools.mjs` 给内部工具目录补登记。两种修复方式都通过了完整验收。

将四种 RGB、四种压力写法和三种箔色组成 48 条附加记录。每份失分产物逐条读取时均报相同的材料缺失异常。只在临时副本中为 `history/read.mjs` 补上内部读取调用，原有各项及 48 条附加记录均恢复正常。额外验证不修改交付物、轨迹或得分。
