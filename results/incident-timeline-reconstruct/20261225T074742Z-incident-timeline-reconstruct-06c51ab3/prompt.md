# 多时钟偏移对齐与故障时间线还原

## 工作场景与目标

你是支付网关稳定性团队的复盘工程师。2026-11-20 支付网关发生可用性故障，监控告警、维护窗口、发布回滚流水、两台主机的时钟心跳样本、探针日志和请求流水分散在多份文件中。不同日志源的时钟偏移不同，必须先估计每台主机的偏移，再统一换算到 UTC；直接使用本地时间、固定 UTC+8 或算术平均偏移都会得到错误结果。请合并 A/B/C 正式修订规则，还原精确到秒的故障时间线、根因部署、MTTR、业务错误率与故障定级，并交付复盘报告包及客观事实纠正表。

## 可用资料（inputs/）

- `policy.md`：基础制度、A 版初始口径、字段说明与客观单位换算定律。
- `im-log.md`：复盘群聊与正式修订记录，含闲聊、未采纳口头提议、草稿批注及 3 份正式修订通知。
- `clock_sync.csv`：心跳时钟样本，列为 `host,local_ts,utc_ts`。`local_ts` 是无时区字符串 `YYYY-MM-DD HH:MM:SS`，`utc_ts` 是 `YYYY-MM-DDTHH:MM:SSZ`。`hostA` 是探针日志来源，`hostB` 是请求日志来源；每台主机有 9~13 个样本，含时钟跳变/误记的离群样本。
- `auth_probe.log`：每行一个 JSON 对象 `{"ts_local":"YYYY-MM-DD HH:MM:SS","status":"ok"|"fail"}`；`ts_local` 是 **hostA 本地时间**，行顺序乱序。
- `requests.csv`：约 2000 行请求流水，列为 `req_id,ts_local,is_probe,status_code`；`ts_local` 是 **hostB 本地时间**。`is_probe` 为字符串 `"1"`（探针请求）或 `"0"`（业务请求），必须精确比较，不能用非空字符串真值判断；`status_code` 为十进制整数。
- `alerts.json`：告警 JSON 列表，字段为 `alert_id,fingerprint,severity,ts_utc`；`severity` 为 `"warning"` 或 `"critical"`，时间本身已是 UTC，列表顺序无保证。
- `maintenance.csv`：列 `start_utc,end_utc`，维护窗口本身已是 UTC。
- `deployments.csv`：列 `deploy_id,ts_utc,action,service`；`action` 为 `"deploy"` 或 `"rollback"`，时间本身已是 UTC，行顺序乱序。
- `handoff/draft_postmortem.md`：前人半成品，混用了旧维护规则、平均偏移、含探针分母及错误括号值，只能批判性参考，不可照搬。

**`inputs/` 下所有文件（含 `handoff/`）必须保持原样，不得新增、删除或修改任何字节。** 评分器逐字节比对文件集合与内容。

## 效力与合并元规则

正式修订通知以 `【正式修订】` 开头并带发送时间与通知编号；只有带该标记的通知有修订效力。本题有效通知为 `【正式修订 N-01】`（A，2026-11-18）、`【正式修订 N-02】`（B，2026-11-19）、`【正式修订 N-03】`（C，2026-11-20）。按发送时间先后，后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款继续有效；群聊闲聊、口头提议（如回溯改成 2 小时、偏移取平均等）、投票和未标正式的草稿批注均不改变规则。

## 多时钟偏移估计与 UTC 换算（写死）

1. 对 `clock_sync.csv` 中每台 host 的每个样本，将 `local_ts` 当作**朴素秒数**直接转换为 epoch 秒，不附加任何时区；将 `utc_ts` 按 UTC 转为 epoch 秒，计算：
   `offset_sec = utc_ts_epoch - local_ts_epoch`。
   因而本地时钟若比 UTC 快，偏移通常为负值；必须保留整数符号。
2. 将该 host 的全部 `offset_sec` 升序排序，取**下中位数**：
   `offset_sec_median = sorted_offsets[(n-1)//2]`。
   n 为奇数时取正中位数；n 为偶数时取中间两个中较小的那个。不得平均、不得剔除离群样本、不得用样本时间再加权。
3. 该 host 的任意本地时间戳统一换算为 UTC：
   `utc_epoch = local_epoch + offset_sec_median`，其中 `local_epoch` 同样按朴素秒数处理。
4. `auth_probe.log` 使用 hostA 的下中位数偏移；`requests.csv` 使用 hostB 的下中位数偏移。gateway 告警、维护窗口与部署表本身已是 UTC，偏移为 0，不再换算。
5. 输出 UTC 时间统一为 `YYYY-MM-DDTHH:MM:SSZ`。hostA、hostB 都必须实际按上述规则计算；固定采用 UTC+8、直接拼接 `Z`、采用算术平均或中位数偶数取均值均不符合规则。

## 时间点与指标精确定义（终态合并口径）

1. **告警有效性（C 覆盖 A/B）**：若告警 `ts_utc` 落在任一维护窗口**闭区间** `[start_utc,end_utc]` 内，窗口内 `warning` 剔除，`critical` 保留；窗口外 warning/critical 均保留。正好等于窗口起止点也算在窗口内。
2. **`t0_utc`**：全部有效告警中最早的 `ts_utc`；同刻取 `alert_id` 字典序最小者（输出时刻相同）。
3. **根因部署**：候选为 `service=="gateway"`、`action=="deploy"` 且 `ts_utc` 在 **`[t0-backtrack_sec,t0)`** 左闭右开窗口内的记录，取 `ts_utc` 最大者，同刻取 `deploy_id` 字典序最大者。其时刻为 `t_deploy_utc`，ID 为 `root_cause_deploy_id`。`backtrack_sec` 使用 N-03 主文 60 分钟按客观定律换算的正确秒数，不得使用括号错值。
4. **`t_rb_utc`**：所有 `action=="rollback"` 且 `ts_utc > t_deploy_utc`（严格大于）的记录中，取最早 `ts_utc`；输入保证存在且最早时刻唯一。
5. **`t3_utc`**：将 hostA 探针按上述偏移换算为 UTC，筛选 `ts_utc >= t_rb_utc`（含等号），按 UTC 升序排列，找到首次连续 3 条 `status=="ok"`，以**第 3 次 ok** 的时刻为 T3。fail 会打断连续序列。
6. **MTTR**：`mttr_seconds = int(t3_utc - t0_utc 的秒数)`，即 `T3-T0`，不是 `T3-t_rb`。
7. **请求统计与定级**：
   - 将 hostB 请求时间换算为 UTC，只统计闭区间 `[t0_utc,t3_utc]` 内且 `is_probe=="0"` 的业务请求；探针请求分子分母均剔除。
   - `total_biz` 为业务请求数，`failed_biz` 为其中 `status_code>=500` 的数量；400/404 不算失败，数据保证 `total_biz>0`。
   - `error_rate_bp = round_half_up(failed_biz*10000/total_biz)`，用 `Decimal` + `ROUND_HALF_UP` 四舍五入到整数 bp。
   - P 级别必须用未舍入精确比值交叉相乘：`failed_biz*10000 >= total_biz*500` 为 `"P1"`；否则 `failed_biz*10000 >= total_biz*p2_bp` 为 `"P2"`；否则 `"P3"`。`p2_bp` 使用 N-02 主文 1% 的正确 bp 换算值，不得使用括号错值，也不得拿四舍五入后的 `error_rate_bp` 判级。

## 客观事实纠正规则

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。

- 以主文规范参数和客观换算定律为唯一权威；括号错误必须纠正。主计算中 P2 阈值与根因回溯窗口必须使用纠正后的值；N-01 采样周期纠正值仅登记，不用于偏移公式。
- 本题客观常量：`1 分钟=60 秒`、`1 小时=60 分钟`、`1%=100 bp`、`1 天=86400 秒`。业务约定参数本身（采样周期、1%/5% 阈值、60 分钟窗口等）不是客观事实，不得改动。
- 交付 `out/corrections.csv`，固定两列 `ref_id,corrected_value`，恰好 3 行，无重复 `ref_id`，集合恰为 `{"N-01","N-02","N-03"}`，行序不限：

| ref_id | corrected_value 格式说明 |
|---|---|
| N-01 | N-01 主文心跳采样周期对应的正确秒数；仅登记 |
| N-02 | N-02 主文 P2 分界百分比对应的正确 bp 数；主计算使用该值 |
| N-03 | N-03 主文根因回溯分钟数对应的正确秒数；主计算使用该值 |

`corrected_value` 必须是无正号、无前导零的十进制非负整数字符串，候选单元格与正确字符串精确比较。

## 交付物（out/）

**`out/` 下只交付以下 5 个文件，不留下多余文件或子目录。** CSV 使用 UTF-8（grader 兼容 BOM），列顺序不限、行顺序不限（按主键排序，拒绝重复主键）；整数列写十进制整数，不写小数点或千分位。JSON 接受任意空白与键顺序，但键集合和值类型严格检查。

1. `clock_offsets.json`：精确结构如下，顶层不得有其他键；`hosts` 按 host 名字典序排列，即 hostA、hostB。`sample_count` 与 `median_offset_sec` 均为 JSON `int`（可为负，不能为 bool/float），`host` 为字符串。

   ```json
   {"hosts":[{"host":"hostA","sample_count":0,"median_offset_sec":0},{"host":"hostB","sample_count":0,"median_offset_sec":0}]}
   ```

   上述 JSON 仅示意字段结构与顺序；实际值必须从输入重算，不得照抄示意数值。

2. `incident.json`：**仅包含 8 个键**：`t0_utc,t_deploy_utc,t_rb_utc,t3_utc`（UTC 格式字符串）、`mttr_seconds`（int）、`root_cause_deploy_id`（str）、`error_rate_bp`（int）、`p_level`（`"P1"|"P2"|"P3"`）。
3. `alerts_clean.csv`：精确列 `fingerprint,alert_count,first_seen_utc,last_seen_utc`，只聚合过滤后的有效告警；按 fingerprint 分组，给出有效条数与最早/最晚 UTC 时刻，主键为 fingerprint，完全无效的指纹不得出现。
4. `postmortem.md`：必须保留下列固定模板骨架；尖括号处填值，原因分析文字可自由撰写。

   ```markdown
   # 支付网关故障复盘报告

   ## 时间线

   | 节点 | UTC 时间 |
   |---|---|
   | T0 | <t0_utc> |
   | 根因部署 | <t_deploy_utc> |
   | 回滚 | <t_rb_utc> |
   | 恢复确认 | <t3_utc> |

   - 根因部署ID：<root_cause_deploy_id>
   - P级别：<p_level>
   - MTTR秒数：<mttr_seconds>
   - hostA偏移秒数：<hostA median_offset_sec>
   - hostB偏移秒数：<hostB median_offset_sec>

   ## 原因分析与改进措施

   <自由撰写根因、影响与改进措施>
   ```

   grader 宽松提取表格 4 行与 5 条 `- ` 键值行，忽略行前后空白并容忍 Markdown 分隔行空格差异。提取值必须与 `incident.json`、`clock_offsets.json` 同步且正确。
5. `corrections.csv`：两列 `ref_id,corrected_value`，恰好 3 行，满足上述规则。
