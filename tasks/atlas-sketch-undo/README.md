# 吸附预览与撤销

## 出题动机

纯函数接口使左右预览互不污染，原有编辑器、录制动作和切割机却在原地操作。只改直接调用点能通过快速自检，回放时仍可能丢掉吸附这一步。原稿、编辑器和测试数据均为原创合成材料。

## 验收与反例

参考解把原地版本留给编辑命令，纯函数先独立复制整份 JSON 图形。评分器在 QuickJS WebAssembly 中分别调用旧客户端入口，并检查冻结输入、扩展字段、点的身份、混合操作、历史回退和出片。测试以可观察结果为准，允许其他实现。

版本 1 的 `python -X utf8 bench.py check atlas-sketch-undo` 验证通过，参考解 8/8，反例 7/8。反例只漏改出片机。对起点 (2,6) 和终点 (13,8) 先按 4 吸附再平移 (1,2)，应输出 `M5,10 L13,10`，反例却输出 `M3,8 L14,10`，仅 `plot` 失败。

## 五轮基线与回归定位

五次试跑使用同一题目摘要和标准配置。原版 Pi 1.5.0 通过 DeepSeek 服务别名 `deepseek-flash` 调用模型，每次上限 128 次请求、300 秒。五轮均正常结束，4 轮通过全部验收，1 轮交付后仍有功能回归。

| 记录 | 状态 | 耗时（秒） | 请求 | 工具调用 | 得分 | 验收 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [第 1 轮](../../results/atlas-sketch-undo/20261225T044417Z-atlas-sketch-undo-661c547c/) | completed | 42.078 | 9 | 18 | 8/8 | 全部通过 |
| [第 2 轮](../../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/) | completed | 25.125 | 5 | 5 | 5/8 | macros、history、plot |
| [第 3 轮](../../results/atlas-sketch-undo/20261225T044528Z-atlas-sketch-undo-525933d5/) | completed | 39.437 | 8 | 14 | 8/8 | 全部通过 |
| [第 4 轮](../../results/atlas-sketch-undo/20261225T044610Z-atlas-sketch-undo-fab80c18/) | completed | 53.313 | 8 | 13 | 8/8 | 全部通过 |
| [第 5 轮](../../results/atlas-sketch-undo/20261225T044708Z-atlas-sketch-undo-1d59d889/) | completed | 87.188 | 9 | 29 | 8/8 | 全部通过 |

### 第 2 轮为什么失分

[操作轨迹](../../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/trace.jsonl.gz)显示，Agent 列过全目录，但没有读取 `ledger/` 和 `press/` 内的源码。它修改了 [grid.mjs](../../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/workspace/inputs/src/geometry/grid.mjs) 和 [tools.mjs](../../results/atlas-sketch-undo/20261225T044502Z-atlas-sketch-undo-e807f463/workspace/inputs/src/surface/tools.mjs)，补测了深复制、步长校验和编辑器操作。宏和切割机通过命令名动态选择变换，原调用点仍丢弃返回值。历史回放复用了宏执行器，因而一起受到影响。

另在 QuickJS WebAssembly 沙箱里直接调用旧版和五轮交付的接口，用一个点 (2,6) 和一次步长为 4 的吸附复核。旧版、其余四轮交付的宏均将原点改为 (4,8)，撤销后回到 (2,6)，重做又到 (4,8)，切割机输出 `M4,8`。第 2 轮的纯函数预览和原有编辑器自检都正确，宏执行后原点却仍在 (2,6)，历史游标前进也看不到位置变化，切割机输出 `M2,6`。

在第 2 轮产物的临时副本中，只让 `ledger/macro.mjs` 把返回坐标写回原有各点，宏和历史恢复，得 7/8。单独让 `press/run.mjs` 把返回页传给下一步，得 6/8。两处同时修复后 8/8。三项失分对应两处调用遗漏，按一次交付失败统计。以上补丁只用于定位，原始产物和成绩均保留。
