# 原子改单与跨库调拨预留重放

## 出题动机

冷库更换预留系统，需要从带更正的流水还原两个历史业务日。批次可以跨站点拆分，订单改动必须作为整体提交，冻结与剩余保质期也会影响能否分配。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `visible_revisions`：观察时点可见版本
- `close_day_6`：第六日完整状态与全量回滚
- `close_day_10`：第十日跨库余额、撤销和更正后的完整状态

关键反例 `close_day_6`：误把改单已成功的一行当成已提交。

## 作者验证

- Revision 2。加入跨库调拨和原子改单，对两个业务截点完整验收。
- 离线验证：`check` 通过，参考解 5/5，关键反例 4/5（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163024Z-hzy-lot-reservation-replay-1cbfd6d0/)，失分 visible_revisions。
- 第 2 轮 [completed 5/5](../../results/hzy-lot-reservation-replay/20261222T163114Z-hzy-lot-reservation-replay-38de24d7/)。
- 第 3 轮 [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163204Z-hzy-lot-reservation-replay-eb502d59/)，失分 visible_revisions。
- 第 4 轮 [completed 4/5](../../results/hzy-lot-reservation-replay/20261222T163311Z-hzy-lot-reservation-replay-c1926b71/)，失分 visible_revisions。
- 第 5 轮 [completed 5/5](../../results/hzy-lot-reservation-replay/20261222T163404Z-hzy-lot-reservation-replay-9a95dbd4/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
