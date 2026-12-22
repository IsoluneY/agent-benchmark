# 分两次揭晓资源的跨情景迁移排程

## 出题动机

迁移第 6 小时才知道人手是 full 还是 reduced，第 10 小时才知道后续窗口是否发生额外冻结。提交可根据观察到的信息分支执行、又能兑现早期共同承诺的排程。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `before_decision`：四情景最早共同承诺
- `before_secondary`：同家族第二个揭晓前的共同工单
- `schedules`：各情景约束及跨情景最优
- `crew_by_hour`：所有占用小时的跨任务核对
- `objective`：最坏结束时间及情景加权目标

关键反例 `before_secondary`：把只能在了解二次冻结后决定的切流计入中间承诺。

## 作者验证

- Revision 3。加入两次揭晓、四个情景、情景加权与延后签收工单。
- 离线验证：`check` 通过，参考解 7/7，关键反例 6/7（已拒绝）。

## 五轮真实基线

- 第 1 轮 [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163024Z-hzy-migration-maintenance-window-22041352/)。
- 第 2 轮 [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163125Z-hzy-migration-maintenance-window-42d8d7eb/)。
- 第 3 轮 [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163255Z-hzy-migration-maintenance-window-b8cb1b9a/)。
- 第 4 轮 [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163425Z-hzy-migration-maintenance-window-228f6463/)。
- 第 5 轮 [completed 7/7](../../results/hzy-migration-maintenance-window/20261222T163546Z-hzy-migration-maintenance-window-d715d77f/)。

全部配置、历史修订和接口异常见[五轮实验报告](../../docs/hzy/five-rounds.md)。
