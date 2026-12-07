# 维护豁免后的SLA赔付审计

## 工作场景与目标

服务商必须对重叠故障去重，并扣除已批准维护后向客户提供SLA核算。重点是半开区间、统计窗口和维护优先级。

## 可用资料与环境

- `inputs/maintenance.json`
- `inputs/outages.json`
- `inputs/policy.json`

材料均为原创合成的固定JSON，无需联网。工作区支持Python标准库和终端工具；采用何种工具或算法不限。

## 业务规则

所有时间为同一天整数分钟，区间均左闭右开。只处理 policy.service 且 severity 在 count_severities 的中断；与 [start,end) 窗口求交，再减所有 approved=true 维护区间。多个中断重叠分钟只算一次。counted_incidents 为在上述扣除后仍剩至少1分钟的事件 id 集合，顺序不限。credit=max(0,总分钟-free_minutes)*credit_per_minute_cents，无额外上限。维护记录不分服务，适用于本服务。

## 完成条件

交付 `out/sla-audit.json`：

```json
{"downtime_minutes":0,"credit_cents":0,"counted_incidents":[]}
```

上述仅为类型示例，不是本题答案。两个数值必须是整数；事件ID数组视为集合，顺序不限，不得重复；无符合事件时为空数组。JSON键序、空白及UTF-8 BOM不限。不要改动或增加 `inputs/` 文件。
