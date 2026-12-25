# 展陈条幅工具的测量接口

## 出题动机

条幅测量原来返回一个二元数组，编辑器团队希望改成具名字段。公开接口是一个很小的改动，现有使用方还包括混合配料台和拿旧卡带重放的便携终端。它们从操作名和物料类别找到工具，在源码中看不到直接调用 `measureRibbon` 的字样。编辑台自检通过时，车间收到的数据形状仍可能发生变化。业务设定、源码和卡带均为原创合成材料。

## 独立验收

[参考解](evaluation/reference.py)修改测量结果和编辑端的解构方式，再在配料与卡带交接处恢复原终端需要的形状。其他物料和轮廓操作沿用原协议。

[评分器](evaluation/grade.py)在独立的 QuickJS WASM 环境中通过公开导出调用提交源码，与手算的光标位置、轮廓、物料消耗和存量卡带输出逐项比对。允许在不同位置适配结果。验收不把候选源码交给宿主 Node 直接执行。沿用仓库根目录的 Node 及 pnpm 安装要求。

## 版本 1 验证

`python -X utf8 bench.py check atlas-ribbon-layout` 通过。参考解 7/7，反例 6/7，仅 `tape` 失败。对旧录制的 `["r",12,["弯路",{"gap":2}]]`，终端原本应输出 `["r",[6,[2,6]]]`，反例会发出 `["r",{"width":6,"stops":[2,6]}]`。编辑台的快速自检只检查预览、定位和轮廓等入口，无法发现这项变化。

另测了按返回类型适配的等价写法，仍为 7/7。只漏掉配料台时为 6/7，仅 `sheets` 失败。这两种写法、参考解和反例都通过了原有自检。

## 五轮真实基线

使用原版 Pi 1.5.0 与 DeepSeek，保持同一题面、输入和 300 秒时限。五轮均正常结束，轨迹中均有自检输出 `studio OK`。逐份使用隔离评分器复评与原分数一致。**五轮中有一轮通过全部验收**，其余四轮在两个下游入口复现了相同的兼容问题。

| 轮次与运行记录 | 用时（秒） | 得分 | 失分项 | 交付源码 | 轨迹 |
| --- | ---: | ---: | --- | --- | --- |
| [第 1 轮](../../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/result.json) | 22.250 | 5/7 | `sheets`、`tape` | [源码](../../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ribbon-layout/20261225T043921Z-atlas-ribbon-layout-ef2061b2/trace.jsonl.gz) |
| [第 2 轮](../../results/atlas-ribbon-layout/20261225T043946Z-atlas-ribbon-layout-0a5c1c89/result.json) | 18.109 | 5/7 | `sheets`、`tape` | [源码](../../results/atlas-ribbon-layout/20261225T043946Z-atlas-ribbon-layout-0a5c1c89/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ribbon-layout/20261225T043946Z-atlas-ribbon-layout-0a5c1c89/trace.jsonl.gz) |
| [第 3 轮](../../results/atlas-ribbon-layout/20261225T044006Z-atlas-ribbon-layout-1c427e3c/result.json) | 19.047 | 5/7 | `sheets`、`tape` | [源码](../../results/atlas-ribbon-layout/20261225T044006Z-atlas-ribbon-layout-1c427e3c/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ribbon-layout/20261225T044006Z-atlas-ribbon-layout-1c427e3c/trace.jsonl.gz) |
| [第 4 轮](../../results/atlas-ribbon-layout/20261225T044027Z-atlas-ribbon-layout-058721ea/result.json) | 30.968 | 7/7 | 无 | [源码](../../results/atlas-ribbon-layout/20261225T044027Z-atlas-ribbon-layout-058721ea/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ribbon-layout/20261225T044027Z-atlas-ribbon-layout-058721ea/trace.jsonl.gz) |
| [第 5 轮](../../results/atlas-ribbon-layout/20261225T044100Z-atlas-ribbon-layout-700e7b67/result.json) | 20.797 | 5/7 | `sheets`、`tape` | [源码](../../results/atlas-ribbon-layout/20261225T044100Z-atlas-ribbon-layout-700e7b67/workspace/inputs/src/) | [压缩轨迹](../../results/atlas-ribbon-layout/20261225T044100Z-atlas-ribbon-layout-700e7b67/trace.jsonl.gz) |

### 两个下游如何失效

第 1、2、3、5 轮均搜索了函数名，只改动 `tools/ribbon.mjs` 和 `studio/preview.mjs`。第 4 轮进一步通读了源文件，修改 `line/routing.mjs` 和 `pocket/board.mjs`，又直接调用配料和回放入口做了验证。这种适配位置与参考解不同，同样通过。

以一张“弯路”条幅为例，每字宽 2，间距 2。第一处停笔在 2，第二处在 6。下面两个调用在隔离环境中分别执行，入口均取自对应版本的 `src/index.mjs`。

```js
packJobs([{id: 'r', kind: 'ribbon', text: '弯路', style: {gap: 2}}])
replay('[["r",12,["弯路",{"gap":2}]]]')
```

- 配料台按操作名和物料类型拼成工具名。旧版和第 4 轮第一项的 `advance` 为 6，`ticks` 为 `[2,6]`。四份失分产物将新对象直接传给数组解构，出现 `TypeError`，无法生成工单。
- 便携终端按旧卡带编号 12 查表，再从大写名称索引取出测量函数。旧版和第 4 轮仍发出 `["r",[6,[2,6]]]`。四份失分产物发出 `["r",{"width":6,"stops":[2,6]}]`，原有读取端不能按下标读取。

在各失分产物的临时副本上，只补配料适配时均升至 6/7，再补卡带适配时均升至 7/7。另将三种物料、七段字稿、两种间距和两种倍率组合成 84 组，对照手算位置检查配料和回放。四份失分产物各通过 56 组，遗漏都集中在条幅的 28 组。修复副本与第 4 轮的原交付均通过 84 组。临时修复与追加检查只用于诊断，没有改写运行记录或改变得分。
