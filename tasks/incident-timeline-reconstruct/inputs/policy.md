# 支付网关故障复盘与多时钟对齐制度（基础制度）

## 1. 数据源与职责

支付网关故障复盘需统一多源时钟、确认根因变更、计算 MTTR 与窗口业务错误率并定级。

- `clock_sync.csv`：hostA/hostB 心跳样本，列 `host,local_ts,utc_ts`；local_ts 不带时区，utc_ts 为 UTC。
- `auth_probe.log`：hostA 本地时间的 JSON 行探针日志，字段 `ts_local,status`。
- `requests.csv`：hostB 本地时间的请求流水，列 `req_id,ts_local,is_probe,status_code`。
- `alerts.json`、`maintenance.csv`、`deployments.csv`：监控告警、维护窗口、发布/回滚流水，时间均已是 UTC。

## 2. A 版初始口径（后续可被正式修订部分覆盖）

- A 版曾暂按所有日志均为 UTC+8 处理；N-01 正式修订后废止固定时区假设，改用 `clock_sync.csv` 的每 host 下中位数样本偏移，精确公式以任务说明为准。
- 告警有效性 A 初版不做维护窗口剔除，全部告警有效；T0 为最早有效告警。
- 根因部署回溯 A 初版为 T0 前 30 分钟，窗口左闭右开，同刻取 deploy_id 字典序最大者。
- 回滚取根因部署时刻严格之后最早一条 rollback；T3 为回滚后（含回滚时刻）首次连续 3 次 ok 的第 3 次时刻。
- MTTR A 初版为 `T3-t_rb`；错误率窗口为 `[T0,T3]`，P 级阈值 5% 与 1%。

## 3. 客观换算定律

- `1 分钟=60 秒`，`1 小时=60 分钟`，`1 天=86400 秒`。
- `1%=100 bp`。
- 正式通知主文中的规范分钟数、小时数、天数和百分比为权威业务约定；括号换算注解与客观定律冲突时必须纠正并按规定用于主计算或登记。

## 4. 半成品说明

`handoff/draft_postmortem.md` 混用了过时维护口径、平均时钟偏移和含探针分母，仅供参考，不可照搬。所有 `inputs/` 文件必须保持原样。
