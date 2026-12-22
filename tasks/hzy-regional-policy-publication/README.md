# 区域帮助中心条款的生效区间与来源合并

## 出题动机

帮助中心将在三个市场同步上线。合规和产品的批准范围、登记日期和生效日期不同，必须生成可核查来源的分段发布清单。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `publication`：跨地区与跨时段按审批优先级生成可追溯段
- `sources`：使用来源完整、消歧正确
- `missing_clause_days`：无来源与显式撤回分开

关键反例 `publication`：清空批准撤回记录的来源，使有意撤回与缺文档不可区分。

## 作者验证

- Revision 1。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，4/5](../../results/hzy-regional-policy-publication/20261222T161210Z-hzy-regional-policy-publication-b8946858/) · `missing_clause_days`
