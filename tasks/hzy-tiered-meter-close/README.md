# 双时点更正下的阶梯用量结账

## 出题动机

计量系统会重发、更正甚至作废用量。账单交接必须按关闭时可知的版本计算，每个客户使用自己的本地日、分段价和峰时附加费。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `visible_revisions`：先按入账截点确定事件版本
- `event_charges`：本地日、阶梯边界、作废和峰时组合计价
- `invoices`：期末精确合计、舍入和抵扣下限

关键反例 `event_charges`：沿用更正前的本地日，导致阶梯额度重置。

## 作者验证

- Revision 1。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，3/5](../../results/hzy-tiered-meter-close/20261222T161223Z-hzy-tiered-meter-close-6fcf3506/) · `event_charges`, `invoices`
