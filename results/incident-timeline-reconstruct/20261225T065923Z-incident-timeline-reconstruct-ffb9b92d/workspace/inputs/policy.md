# 支付网关故障复盘与定级制度（基础制度）

## 1. 复盘职责与数据源
支付网关发生可用性故障后，SRE 与值班经理需还原事故时间线、确认根因变更、计算恢复时长（MTTR）与窗口业务错误率，并给出故障定级（P1/P2/P3）。

输入数据源说明：
- `alerts.json`：监控系统原始告警列表，字段 `alert_id`（唯一告警 ID）、`fingerprint`（告警指纹，用于聚合）、`severity`（`"warning"` 或 `"critical"`）、`ts_utc`（UTC 时间，格式 `YYYY-MM-DDTHH:MM:SSZ`）。
- `maintenance.csv`：已审批的变更维护窗口，列为 `start_utc, end_utc`（UTC，闭区间）。
- `deployments.csv`：发布与回滚事件流水，列为 `deploy_id, ts_utc, action, service`，其中 `action` 为 `"deploy"` 或 `"rollback"`，`service` 如 `"gateway"`、`"billing-api"`、`"frontend"`。行顺序不保证时间有序。
- `auth_probe.log`：探针执行日志（`.log` 后缀，每行一条 JSON 对象），格式为 `{"ts_local":"YYYY-MM-DD HH:MM:SS","status":"ok"|"fail"}`。`ts_local` 为**不带时区的网关机房本地时间**，行顺序乱序，不保证按时间排列。
- `requests.csv`：请求采样流水，约 2000 行，列为 `req_id, ts_utc, is_probe, status_code`。`is_probe` 取 `"1"`（探针产生的请求）或 `"0"`（真实业务请求）；`status_code` 为 HTTP 状态码整数（如 200、400、500、503）。行顺序乱序。

## 2. A 版初始口径（后续可被正式修订部分覆盖）
- 告警有效性（A 初版）：暂不做维护窗口剔除，所有告警均视为有效。
- T0 定义：有效告警中最早的告警时间。
- 根因部署回溯：在 T0 之前规定分钟数的回溯区间内查找 `service == "gateway"` 且 `action == "deploy"` 的记录（区间左闭右开，按 `ts_utc` 最新者为准，同刻取 `deploy_id` 字典序最大者）。A 初版回溯窗口为 30 分钟。
- 回滚时刻 `t_rb`：`ts_utc` 严格大于根因部署时刻且 `action == "rollback"` 的最早一条记录的时刻。
- 恢复确认 T3：从探针日志中筛出 `ts_utc >= t_rb` 的记录按时间升序排列，首次连续 3 条 `status` 为 `"ok"` 时，以第 3 次 `"ok"` 发生的时刻作为恢复确认时刻 T3。
- MTTR（A 初版）：定义为 `t3 - t_rb`（从回滚完成起算到恢复确认）。
- 错误率统计窗口：闭区间 `[t0, t3]`。P 级别阈值：错误率 `>= 5%` 为 `P1`；`>= 1%` 且 `< 5%` 为 `P2`；`< 1%` 为 `P3`。

## 3. 客观换算定律
- 时间单位：`1 小时 = 60 分钟`，`1 分钟 = 60 秒`；8 小时固定时区偏移无时夏令时变化。
- 比例与基点：`1% = 100 bp`。
- 正式修订通知主文中的规范分钟数、小时数、百分比为权威业务约定；若括号内换算注解与上述定律不符，属客观换算笔误，须按主文参数与客观定律纠正并用于主计算。

## 4. 半成品说明
`handoff/draft_postmortem.md` 是上一班同事留下的复盘草稿，混用了过时口径和换算错误，仅供参考，不可照搬。所有 `inputs/` 文件必须保持原样。
