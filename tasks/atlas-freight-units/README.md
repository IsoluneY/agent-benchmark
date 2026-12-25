# 货运开单器保留原单位

## 动机与材料

已有开单库把客户填写的数值直接化成克。客服想看到输入单位，于是一个读取函数开始返回带单位的对象。现有站点仍有数值列和定宽纸单。如果只检查函数名的直接调用方，旧站点可能拿到嵌套对象，纸单也可能出现对象的字符串表示。全部源码、单据与测试均为原创合成。

## 验收设计

[参考解](evaluation/reference.py)改造读取器，让开单和改单取对象中的克数，并在列布局和旧模板的注册位置适配原有数值契约。项目中两个注册入口都从标准读取器名称派生映射，原来的数值语义可直接在旧源码中复现。旧布局支持任意列标题和业务键名。

[评分器](evaluation/grade.py)将交付的 .mjs 源码送入仓库自带的 QuickJS WebAssembly 隔离运行时。每个测试单独载入模块，核对返回值、异常、开单改重、配载、自由列、纸单和其他读取器。评分时使用可信测试数据，不能靠修改自检文件得分。先按根目录说明用 pnpm 安装依赖。

## 版本 1 验证

`python -X utf8 bench.py check atlas-freight-units` 通过。参考解 7/7，反例 6/7。反例仅漏掉已保存的导入布局，仍能完成柜台自检。

## 五轮真实验证

使用相同的输入、验收器和基线，每轮从全新工作区开始。点击轮次查看完整证据。

| 运行 | 耗时（秒） | 得分 | 未通过 |
| --- | ---: | ---: | --- |
| [第 1 轮](../../results/atlas-freight-units/20261225T043921Z-atlas-freight-units-77e06df2/) | 38.469 | 7/7 | 无 |
| [第 2 轮](../../results/atlas-freight-units/20261225T044002Z-atlas-freight-units-e3648f70/) | 18.062 | 5/7 | layouts、slips |
| [第 3 轮](../../results/atlas-freight-units/20261225T044022Z-atlas-freight-units-d9923465/) | 21.250 | 5/7 | layouts、slips |
| [第 4 轮](../../results/atlas-freight-units/20261225T044045Z-atlas-freight-units-0af17bb5/) | 21.219 | 5/7 | layouts、slips |
| [第 5 轮](../../results/atlas-freight-units/20261225T044109Z-atlas-freight-units-9ec6573d/) | 23.094 | 5/7 | layouts、slips |

五次均正常结束。第 1 轮读到了导入和纸单的注册代码，改动四个模块，通过全部验收。后四轮只改动质量读取器和开单页，快速自检均通过，却在同样两个业务入口失分。

向旧布局输入一列 X，读取器为 mass，目标键为 net。原版和第 1 轮会把 1.2kg 交成数值 1200。第 2 至 5 轮交成了含 grams 和 unit 的对象。旧纸单模板的 MASS 栏应打印 1200，实际得到 `[object Object]`。

在隔离环境下重放每份失分交付，临时只补 [exchange/dictionary.mjs](inputs/src/exchange/dictionary.mjs) 的适配，导入恢复，得分为 6/7。再补 [paper/names.mjs](inputs/src/paper/names.mjs) 的适配，纸单恢复到 1200，得分为 7/7。临时修改只用于排查，未覆盖原始记录。
