# 揭晓故障前可承诺的双情景迁移排程

## 出题动机

迁移开始时值班资源尚未完全确定。到第 6 小时才能确认是正常情况还是缩编和额外冻结。上线前需要为两种情况准备可执行的安排，同时兑现揭晓前的共同承诺。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `before_decision`：两情景揭晓前严格同一开工承诺
- `schedules`：两情景各自可行且组合全局最优
- `crew_by_hour`：工单跨时段的人力累积
- `objective`：最坏结束和总加权结束均准确

关键反例 `before_decision`：把揭晓后才启动的工单误记为揭晓前的强制承诺。

## 作者验证

- Revision 2。首轮基线全过，加入揭晓前共同承诺及两个可用性情景。
- 离线验证：`check` 通过，参考解 6/6，关键反例 5/6（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，5/5](../../results/hzy-migration-maintenance-window/20261222T161208Z-hzy-migration-maintenance-window-13d0e341/)
  - revision 2，[completed，6/6](../../results/hzy-migration-maintenance-window/20261222T161753Z-hzy-migration-maintenance-window-3dc8b8f7/)
