# 多快照工厂级配方覆盖与缺料清单

## 出题动机

缺料日报要从通用配方迁移到工厂级配置。历史快照只能看到当时登记的配方和库存，还要区分工厂停用展开与回退到全局配方。 所有模式和数据为本题原创合成。

## 验收设计

在独立的内存 SQLite 实例中为每组测试加载可信 schema 和数据，然后仅执行候选的查询语句。只读连接与授权器拒绝修改操作及访问非题目表；限制语句量和结果行数。评分按列名和行多重集比较，接受等价查询和不同的行顺序。参考解是可复用的 SQL，预期结果另由 Python 独立计算并固化为夹具。

- `example`：基础实例
- `override_no_fallback`：厂级不透明覆盖挡住高优先级全局配方，即使不透明记录有陈旧明细
- `path_rounding`：相同子件路径分别向上取整与应用最小领料量，再汇总且订单数去重
- `record_ties`：同一优先级按登记时点，仍并列按配方 ID；快照变动导致路线变化
- `empty`：空订单快照与完全没有有效明细的叶子血缘

关键反例 `override_no_fallback`：全局优先级比工厂优先级大时，错误地忽略工厂专属覆盖。

## 作者验证

- Revision 2。扩充为多快照、厂级替换、路径级取整及去重来源。
- 离线验证：`check` 通过，参考解 6/6，关键反例 4/6（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163024Z-hzy-dated-bom-shortages-86d178c2/)。
- 第 2 轮 [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163131Z-hzy-dated-bom-shortages-1d008092/)。
- 第 3 轮 [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163223Z-hzy-dated-bom-shortages-13fc0c76/)。
- 第 4 轮 [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163248Z-hzy-dated-bom-shortages-19925b69/)。
- 第 5 轮 [completed 6/6](../../results/hzy-dated-bom-shortages/20261222T163345Z-hzy-dated-bom-shortages-68864d20/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
