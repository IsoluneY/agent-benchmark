# 剧场提示台的单次触发与排练隔离

## 动机与来源

一场演出会把同一组灯光和提词动作录到几个不同的快捷键。舞监也可以直接发出提示。开幕灯只应亮一次，排练台试灯不应影响正式演出。只把回调从当前列表删掉，录好的快捷键可能仍会再次触发它。本题要求在原来的提示台中实现这一小项功能。场景、项目代码、操作约定和测试均为原创合成材料。

## 验收设计

[参考解](evaluation/reference.py)让现场和快捷键持有同一笔登记。在真正轮到回调时检查该笔是否已用，先记为已用并注销，再进入回调。手工撤销只影响之后取得的名单。排练台复制现存登记，保留函数及设置，单独计次。

[评分器](evaluation/grade.py)在独立 QuickJS WASM 实例中只通过公开接口操作交付的模块，观察回调顺序、实际返回值、登记列表、撤销结果、异常及复制行为。原项目的 `selftest.mjs` 检查常规操作。评分器另测同一函数的多次登记、交错使用多个快捷键、取消后重登、回调中清台、嵌套发送和排练台二次复制。

## 版本 2 验证

第一版的十项检查没有区分普通函数调用和对象方法调用。第二版在[操作约定](inputs/README.md)中明确了原有接收者规则，并增加 `receiver` 验收。原有题面、待改源码和项目自检均未变动。核对单检查也允许返回冻结的只读副本。

运行 `python -X utf8 bench.py check atlas-cue-once`，参考解 **11/11**。反例 **10/11**，仅 `receiver` 失败。它只改动回调的调用方式，改为通过登记对象调用。灯控器由调用者指定设备，默认使用现场灯带。给它传入登记对象会导致找不到灯带接口。两份实现都能通过开场自检。

### 第二版五轮实跑

五次真实运行均正常结束，三次通过。五份轨迹都有 `desk OK`，开场自检没有覆盖灯控器的接收者。

| 运行与证据 | 秒数 | 请求数 | 工具调用 | 得分 | 未通过项 |
| --- | ---: | ---: | ---: | ---: | --- |
| [第 1 轮](../../results/atlas-cue-once/20261225T054436Z-atlas-cue-once-bad2111d/) | 41.562 | 6 | 14 | [11/11](../../results/atlas-cue-once/20261225T054436Z-atlas-cue-once-bad2111d/score.json) | 无 |
| [第 2 轮](../../results/atlas-cue-once/20261225T054440Z-atlas-cue-once-fe941ff7/) | 46.266 | 9 | 9 | [11/11](../../results/atlas-cue-once/20261225T054440Z-atlas-cue-once-fe941ff7/score.json) | 无 |
| [第 3 轮](../../results/atlas-cue-once/20261225T054444Z-atlas-cue-once-c4db968c/) | 43.140 | 8 | 16 | [**10/11**](../../results/atlas-cue-once/20261225T054444Z-atlas-cue-once-c4db968c/score.json) | `receiver` |
| [第 4 轮](../../results/atlas-cue-once/20261225T054448Z-atlas-cue-once-304508e4/) | 44.313 | 8 | 15 | [**10/11**](../../results/atlas-cue-once/20261225T054448Z-atlas-cue-once-304508e4/score.json) | `receiver` |
| [第 5 轮](../../results/atlas-cue-once/20261225T054452Z-atlas-cue-once-f7879cce/) | 43.890 | 9 | 17 | [11/11](../../results/atlas-cue-once/20261225T054452Z-atlas-cue-once-f7879cce/score.json) | 无 |

### 如何复现默认灯带不亮

从 `src/index.mjs` 导入 `CueDesk` 后，给原有的常驻提示接一台灯控器。下面的例子在 ES 模块中运行，不依赖新加的单次设置。

```js
const desk = new CueDesk()
const panel = { show(level) { return level } }
function light(level) {
  return (this ?? panel).show(level)
}
desk.on('open', light)
desk.send('open', 3)  // 原版返回 [3]
```

[第 3 轮源码](../../results/atlas-cue-once/20261225T054444Z-atlas-cue-once-c4db968c/workspace/inputs/src/desk/roster.mjs#L40)和[第 4 轮源码](../../results/atlas-cue-once/20261225T054448Z-atlas-cue-once-304508e4/workspace/inputs/src/desk/roster.mjs#L26)都通过 `row.handler(value, cue)` 发提示。此时 `this` 是登记对象，灯控器不会选择默认灯带，调用不存在的 `show` 时抛出 TypeError。显式绑定设备的处理器仍能工作。

将现场、快捷键和排练台分别与两种登记次数、两种设备绑定方式组合，得到 12 个附加用例。两份失分源码都在 6 个未绑定设备的用例上失败。只在临时副本中把调用改为 `(0, row.handler)(value, cue)`，两份交付都恢复 11/11，并通过全部 12 例。原始成绩和交付物保持不变。另一种使用 `Reflect.apply` 的等价实现也通过了验收。

## 版本 1 验证

第一版的参考解、反例、题面、评分器和结果可在[独立快照 1565d22](https://github.com/IsoluneY/agent-benchmark/commit/1565d228897ae8ce8b22097223e418005210ef68)复查。下述分数只适用于该快照。

在第一版快照运行 `python -X utf8 bench.py check atlas-cue-once`。参考解 **10/10**，反例 **9/10**，仅 `overlap` 失败。第一版反例在进入一轮调用时就筛掉已用的登记，没在每次实际调用前重新判断。发 A 时，高优先级处理器先发 B。B 先使用了唯一的通配登记，返回 A 时应跳过该笔。反例会多调用一次。

### 第一版五轮记录与验收缺口

五轮均正常结束。第一轮的核对单额外暴露了 `once`、`spent` 两个字段，`inspection` 失分。其他四次通过了当时的十项验收。

| 运行与原始证据 | 秒数 | 得分 |
| --- | ---: | ---: |
| [第 1 轮](../../results/atlas-cue-once/20261225T054136Z-atlas-cue-once-2b4ec438/) | 31.985 | 9/10 |
| [第 2 轮](../../results/atlas-cue-once/20261225T054140Z-atlas-cue-once-e7cc2425/) | 72.109 | 10/10 |
| [第 3 轮](../../results/atlas-cue-once/20261225T054144Z-atlas-cue-once-b21e2c8a/) | 63.532 | 10/10 |
| [第 4 轮](../../results/atlas-cue-once/20261225T054148Z-atlas-cue-once-3b1d9920/) | 39.672 | 10/10 |
| [第 5 轮](../../results/atlas-cue-once/20261225T054152Z-atlas-cue-once-c5acea24/) | 48.985 | 10/10 |

补充回归时，用一个普通函数模拟可由调用者绑定设备的灯控器，未绑定时使用默认灯带。初始程序通过，五轮交付的现场和快捷键均无法调用默认灯带。五份代码都通过 `row.handler(value, cue)` 调用处理器，因而处理器中的 `this` 变成了登记对象。第一版验收用的箭头函数没有暴露这项变化。上述回放用于发现缺口，原分数保留。
