# 带跨组剔除与迟到退款的实验结案

## 出题动机

产品团队要发布一次分层 A/B 实验的固定窗口结果。日志里有跨组曝光、同刻重复、迟到修订及边界订单，不能直接按最后一次曝光或总人数粗算。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `enrolled`：有效曝光、同刻消歧和跨组筛选
- `excluded`：账号剔除分型
- `attribution`：以可见修订及随访边界归因
- `strata`：转化以账号为单位，分层分母完整
- `adjusted_lift`：固定权重的精确分层差

关键反例 `attribution`：用更正前仍在随访窗内的订单计转化。

## 作者验证

- Revision 1。
- 离线验证：`check` 通过，参考解 7/7，关键反例 6/7（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，7/7](../../results/hzy-stratified-experiment-close/20261222T161223Z-hzy-stratified-experiment-close-99eb84ff/)
