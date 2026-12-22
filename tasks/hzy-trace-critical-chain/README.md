# 跨主机构建证据链回溯

## 出题动机

产线同时重试多个阶段。最快完成的单条记录并不一定消费了正确版本。发布审计需要在若干历史视点重建可兼容的完整交付证据链。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `plans`：三个历史视点独立做兼容性全量选择与含排队链
- `last_visible_revision`：按视点接受更正，保留非成功版本
- `last_accepted_intervals`：最终成功尝试的校时区间

关键反例 `plans`：更正到达后沿用旧证据链，误报可发布。

## 作者验证

- Revision 2。首轮基线全过，增加多视点修订、跨主机消费约束和全量组合选择。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，6/6](../../results/hzy-trace-critical-chain/20261222T161225Z-hzy-trace-critical-chain-54e54635/)
  - revision 2，[completed，5/5](../../results/hzy-trace-critical-chain/20261222T161817Z-hzy-trace-critical-chain-f4c4db82/)
