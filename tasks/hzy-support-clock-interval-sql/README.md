# 可追溯的加权营业时钟及超线首分钟

## 出题动机

支持团队要用可复用查询核算多次报表快照。营业日历可以关停和重开，暂停和恢复可重叠，工单逾期按服务倍率累计。必须返回首次超线的实际分钟。 所有模式和数据为本题原创合成。

## 验收设计

在独立的内存 SQLite 实例中为每组测试加载可信 schema 和数据，然后仅执行候选的查询语句。只读连接与授权器拒绝修改操作及访问非题目表；限制语句量和结果行数。评分按列名和行多重集比较，接受等价查询和不同的行顺序。参考解是可复用的 SQL，预期结果另由 Python 独立计算并固化为夹具。

- `example`：基础实例
- `priority_closure`：正确选营业重开与同权恢复信号，计算加权超线首分钟
- `newest_before_filter`：先按知识截点取修订，再过滤撤销和区间覆盖
- `limits`：无营业、精确等预算、半开收尾、首分钟跨线和零时长
- `large_intervals`：跨千万分钟的开放暂停和远晚于结单的日历

关键反例 `priority_closure`：信号同权时保留暂停而没有按明文让恢复优先。

## 作者验证

- Revision 2。加入覆盖日历、冲突信号、加权计费及首次超线时点。
- 离线验证：`check` 通过，参考解 6/6，关键反例 3/6（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163024Z-hzy-support-clock-interval-sql-d1d9a557/)。
- 第 2 轮 [completed 4/6](../../results/hzy-support-clock-interval-sql/20261222T163141Z-hzy-support-clock-interval-sql-486f731b/)，失分 example、limits。
- 第 3 轮 [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163255Z-hzy-support-clock-interval-sql-47fc3dcb/)。
- 第 4 轮 [completed 6/6](../../results/hzy-support-clock-interval-sql/20261222T163401Z-hzy-support-clock-interval-sql-5cfa3f66/)。
- 第 5 轮 [completed 4/6](../../results/hzy-support-clock-interval-sql/20261222T163546Z-hzy-support-clock-interval-sql-4b2eeed3/)，失分 example、limits。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
