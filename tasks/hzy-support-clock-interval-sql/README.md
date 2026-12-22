# 支持工单营业时钟与暂停区间 SQL

## 出题动机

运营要将工单耗时统计改成实时查询。计时只发生在营业区间，重复营业日历和暂停段不能双计，较晚登记的撤销也不能倒灌到已关闭报表。 所有模式和数据为本题原创合成。

## 验收设计

在独立的内存 SQLite 实例中为每组测试加载可信 schema 和数据，然后仅执行候选的查询语句。只读连接与授权器拒绝修改操作及访问非题目表；限制语句量和结果行数。评分按列名和行多重集比较，接受等价查询和不同的行顺序。参考解是可复用的 SQL，预期结果另由 Python 独立计算并固化为夹具。

- `example`：基础实例
- `late_revision`：仅最新可见版本可暂停，晚到更正和可见撤销分别处理
- `overlap_union`：业务窗口和暂停均有重叠，两个并集相交仅扣一次
- `cutoffs_and_zero`：工单开关边界、零忙时和出现在截点的开放暂停
- `long_timeline`：跨度过大，不能逐分钟展开；只按端点合并

关键反例 `late_revision`：漏掉恰好在截点登记的撤销，将已撤回暂停继续扣减。

## 作者验证

- Revision 1。
- 离线验证：`check` 通过，参考解 6/6，关键反例 3/6（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[provider_error，1/6](../../results/hzy-support-clock-interval-sql/20261222T161103Z-hzy-support-clock-interval-sql-a15da48c/) · `example`, `late_revision`, `overlap_union`, `cutoffs_and_zero`, `long_timeline`
  - revision 1，[completed，6/6](../../results/hzy-support-clock-interval-sql/20261222T161136Z-hzy-support-clock-interval-sql-5cba6da9/)
