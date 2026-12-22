# 多层地域继承下的双时态条款发布查询

## 出题动机

帮助中心要为多个层级的区域和不同签发快照生成条款时间表。最终文案旁必须保留来源编号与修订，审批撤回和缺文档的审计语义不同。 所有模式和数据为本题原创合成。

## 验收设计

在独立的内存 SQLite 实例中为每组测试加载可信 schema 和数据，然后仅执行候选的查询语句。只读连接与授权器拒绝修改操作及访问非题目表；限制语句量和结果行数。评分按列名和行多重集比较，接受等价查询和不同的行顺序。参考解是可复用的 SQL，预期结果另由 Python 独立计算并固化为夹具。

- `example`：基础实例
- `deep_and_rank`：祖先任意层继承、职责高于地域、同职责更近地区优先
- `cancel_and_gap`：先取可见版本再覆盖；取消不出段，撤回有来源，空档完整
- `same_copy`：同文案但来源不同不得合并，候选边界无赢家变化时必须合并
- `full_grid_without_revisions`：无版本时仍完整列出地区、条款和快照笛卡尔网格

关键反例 `deep_and_rank`：先比地域深度，导致低角色近站覆盖高角色祖先。

## 作者验证

- Revision 2。改成交付可复用查询，新增递归区域继承、版本取消、完整区间无缝覆盖和隐藏夹具。
- 离线验证：`check` 通过，参考解 6/6，关键反例 4/6（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163522Z-hzy-regional-policy-publication-54196c7b/)。
- 第 2 轮 [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163608Z-hzy-regional-policy-publication-41e7f6eb/)。
- 第 3 轮 [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163634Z-hzy-regional-policy-publication-aaa4be7e/)。
- 第 4 轮 [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163700Z-hzy-regional-policy-publication-72833c08/)。
- 第 5 轮 [completed 6/6](../../results/hzy-regional-policy-publication/20261222T163737Z-hzy-regional-policy-publication-d97b1f73/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
