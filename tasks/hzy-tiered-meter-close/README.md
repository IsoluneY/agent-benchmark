# 共享阶梯池迁移后的双快照账单重算

## 出题动机

多个客户共享日阶梯池。预关账后收到更正计量和追溯归属关系，结算需要重算每笔计费、池内分币和抵扣，以及从预账单到正式账单的调整额。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `preclose`：预账单池归属、阶梯与分币
- `final`：跨账户共享档及追溯更正、池级抵扣
- `payable_delta`：池和账户在两版账单上的有符号差额

关键反例 `final`：只收基础和超额档，遗漏峰时附加费。

## 作者验证

- Revision 3。明确每日当地峰时，加入池内跨日额度结转。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 2/5](../../results/hzy-tiered-meter-close/20261222T164328Z-hzy-tiered-meter-close-ddfe8c77/)，失分 preclose、final、payable_delta。
- 第 2 轮 [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164514Z-hzy-tiered-meter-close-b91d205a/)。
- 第 3 轮 [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164621Z-hzy-tiered-meter-close-45b396f7/)。
- 第 4 轮 [completed 4/5](../../results/hzy-tiered-meter-close/20261222T164730Z-hzy-tiered-meter-close-0a1b653f/)，失分 payable_delta。
- 第 5 轮 [completed 5/5](../../results/hzy-tiered-meter-close/20261222T164926Z-hzy-tiered-meter-close-1f8f0b9c/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
