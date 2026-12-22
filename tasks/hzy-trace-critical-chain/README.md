# 多版本构建证据链、双交付端与共最优审计

## 出题动机

发布系统允许重试阶段、复用同标号构件和共用执行泳道。审计要在正常、主机不可用、后续更正三个观察面上恢复可行发布组合，并记录所有同样优的替代尝试。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `normal`：正常下的泳道、构件兼容与共最优组合
- `missing_host`：禁用主机后重算全量约束
- `corrected`：更正后切换候选及重新消歧

关键反例 `corrected`：追溯更正已终止尝试，但仍保留旧成功状态。

## 作者验证

- Revision 3。加入可见性视图、泳道冲突、双交付端和全部并列最优选择。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163522Z-hzy-trace-critical-chain-ac3240fa/)。
- 第 2 轮 [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163551Z-hzy-trace-critical-chain-023db027/)。
- 第 3 轮 [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163611Z-hzy-trace-critical-chain-68b8698e/)。
- 第 4 轮 [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163644Z-hzy-trace-critical-chain-2c2d5ed4/)。
- 第 5 轮 [completed 5/5](../../results/hzy-trace-critical-chain/20261222T163712Z-hzy-trace-critical-chain-61eeb7e6/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
