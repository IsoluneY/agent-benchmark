# 多次质量处理后的召回推演与外勤排程

## 出题动机

质控需要同时保留预告和终报。改配方、撤销原料信号及按来源处理可能改变一批货的复检范围。外勤运力有限，要选一组送达记录优先跟进。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `preview`：预告观察面的配方、质检和物流
- `final`：终报的精确信号衰减和阈值通知
- `trigger_sets`：逐行完整列出所有最小触发来源集合
- `field_plan`：不可拆分拜访的精确多目标优化

关键反例 `final`：对处理完全解除的来源继续向下游传播。

## 作者验证

- Revision 4。明确空版本语义，新增最小触发来源集的反事实解释。
- 离线验证：`check` 通过，参考解 6/6，关键反例 5/6（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164328Z-hzy-batch-recall-cutoff-b68cdae8/)。
- 第 2 轮 [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164425Z-hzy-batch-recall-cutoff-2ed2630e/)。
- 第 3 轮 [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164519Z-hzy-batch-recall-cutoff-b06d9ada/)。
- 第 4 轮 [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164622Z-hzy-batch-recall-cutoff-02dc7fb8/)。
- 第 5 轮 [completed 6/6](../../results/hzy-batch-recall-cutoff/20261222T164744Z-hzy-batch-recall-cutoff-a829f0e1/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
