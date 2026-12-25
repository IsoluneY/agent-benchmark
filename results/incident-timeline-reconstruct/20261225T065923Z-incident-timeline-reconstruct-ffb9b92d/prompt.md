# 多源日志故障时间线还原与复盘一致性

## 工作场景与目标

你是支付网关稳定性团队的复盘工程师。2026-11-20 支付网关发生可用性故障，现有监控告警、维护窗口、发布回滚流水、本地时区探针日志与请求采样流水分散在多份文件中。请合并有效的正式修订规则，还原精确到秒（UTC）的故障时间线、根因部署、MTTR、业务错误率与故障定级，产出复盘报告包及正式通知客观事实纠正表。

## 可用资料（inputs/）

- `inputs/policy.md`：基础制度、A 版初始口径、各数据文件字段说明与客观单位换算定律。
- `inputs/im-log.md`：复盘群聊与正式修订通知记录，含闲聊噪音、未采纳口头提议、草稿批注以及 3 份正式修订通知。
- `inputs/alerts.json`：原始告警 JSON 列表，元素字段为 `alert_id`（唯一字符串）、`fingerprint`（告警指纹字符串）、`severity`（`"warning"` 或 `"critical"`）、`ts_utc`（`YYYY-MM-DDTHH:MM:SSZ` 格式的 UTC 字符串）。列表元素顺序无保证。
- `inputs/maintenance.csv`：维护窗口表，列为 `start_utc, end_utc`（UTC 时间字符串）。可存在多个维护窗口。
- `inputs/deployments.csv`：发布/回滚事件 CSV，列为 `deploy_id, ts_utc, action, service`；`action` 为 `"deploy"` 或 `"rollback"`，`service` 取值如 `"gateway"`、`"billing-api"`、`"frontend"`。行顺序乱序。
- `inputs/auth_probe.log`：探针日志文件（虽然后缀为 `.log`，但**每行是一个独立 JSON 对象**），格式为 `{"ts_local":"2026-11-20 11:12:05","status":"ok"}` 或 `{"ts_local":"...","status":"fail"}`。`ts_local` 是**无时区的本地时间**（格式 `YYYY-MM-DD HH:MM:SS`），固定按 **UTC+8** 解释（无夏令时）；行顺序乱序。
- `inputs/requests.csv`：请求采样流水（约 2000 行），列为 `req_id, ts_utc, is_probe, status_code`。`is_probe` 是字符串 `"1"`（探针请求）或 `"0"`（业务请求），**注意非空字符串 `"0"` 在布尔语境为真，必须按字符串或整数精确比较**；`status_code` 为十进制整数状态码（如 200、400、500、503）。行顺序乱序。
- `inputs/handoff/draft_postmortem.md`：前人留下的半成品复盘草稿。**仅供参考，绝不可照搬**：草稿把维护窗口内告警全部删掉导致 T0 偏晚、直接拿本地时间拼 `Z` 当时区换算（未减 8 小时）、分母和分子混入大量探针请求，并照抄了错误的括号换算值。

**`inputs/` 下所有文件（含 `handoff/`）必须保持原样，不得新增、删除或修改任何字节。** 评分器会逐字节比对输入文件集合与内容。

## 效力与合并元规则

材料中的正式修订通知以 `【正式修订】` 开头并带发送时间与通知编号；只有带该标记的通知有修订效力。本题有效通知为 `【正式修订 N-01】`（A，2026-11-18）、`【正式修订 N-02】`（B，2026-11-19）、`【正式修订 N-03】`（C，2026-11-20）三个通知块。按发送时间先后，后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款继续有效；群聊闲聊、口头提议（如回溯改成 2 小时等）、投票接龙和未标正式的草稿批注均不改变规则。

## 时间点与指标精确定义（终态合并口径）

所有输出的 UTC 时间戳字符串统一采用 `YYYY-MM-DDTHH:MM:SSZ` 格式（如 `2026-11-20T03:12:05Z`）。计算时可把该格式字符串解析为 UTC `datetime`（时区 UTC）。

1. **告警有效性（C 终版规则，覆盖 A 无剔除与 B 全删）**：对每条告警，若其 `ts_utc` 落在任一维护窗口**闭区间** `[start_utc, end_utc]` 内（含正好等于 `start_utc` 或 `end_utc` 的时刻）：
   - 若 `severity == "warning"` → **剔除（无效）**；
   - 若 `severity == "critical"` → **保留（有效）**。
   若不在任何维护窗口内，则无论 `warning` 还是 `critical` **全部有效**。

2. **`t0_utc`（T0）**：全部有效告警中最早的 `ts_utc`。若最早时刻有多条并列，取其中 `alert_id` 字典序最小那条的时刻（时刻值相同，输出时间字符串一致）。

3. **`t_deploy_utc` 与 `root_cause_deploy_id`（根因部署）**：
   - 候选条件：`service == "gateway"` 且 `action == "deploy"`，且 `ts_utc` 落在窗口 **`[t0 - backtrack_sec, t0)`（左闭右开：包含正好等于 `t0 - backtrack_sec` 的部署，排除正好等于 `t0` 的部署）** 内。
   - 在候选中按 `ts_utc` 最大者选取；若同一时刻有多条候选，取 `deploy_id` 字典序最大者。
   - 该记录的 `ts_utc` 即 `t_deploy_utc`，`deploy_id` 即 `root_cause_deploy_id`。
   - 其中 `backtrack_sec` 取 **N-03 主文规定的回溯分钟数**按客观定律 `1 分钟 = 60 秒` 换算得到的正确秒数（即 N-03 括号换算错误纠正后的正确秒数；N-03 的 60 分钟主文覆盖 N-01 旧的 30 分钟回溯窗口，切勿采用 N-03 括号错值）。

4. **`t_rb_utc`（回滚时刻）**：在所有 `action == "rollback"` 且 **`ts_utc > t_deploy_utc`（严格大于根因部署时刻，等于不算）** 的记录中，取 `ts_utc` 最早一条的 `ts_utc`（输入数据保证存在且最早时刻唯一）。

5. **探针时区换算与 `t3_utc`（恢复确认时刻）**：
   - 解析 `auth_probe.log` 每一行 JSON 的 `ts_local` 与 `status`。`ts_local` 按 UTC+8 解释：换算到 UTC 需**减去 8 小时**，即用 `tz_offset_sec` 秒（`tz_offset_sec` 为 N-01 主文 8 小时按 `1 小时 = 60 分钟`、`1 分钟 = 60 秒` 换算出的正确秒数，也即 N-01 括号换算错误纠正后的值）从本地时刻中减去该秒数得到 UTC 时刻 `ts_utc`（注意本地跨午夜时 UTC 日期可能回退到前一天）。
   - 从全部探针中筛选 **`ts_utc >= t_rb_utc`（含正好等于 `t_rb_utc` 的探针）** 的记录，按 `ts_utc` 升序排列（若同一时刻多条保持彼此相对顺序不影响 ok/fail 序列时应先稳定排序，输入数据保证连续 ok 判定结果唯一）。
   - 找到首次连续 3 条 `status == "ok"` 的序列，取其中**第 3 次 `ok` 的时刻**作为 `t3_utc`（不是第 1 次的时刻；数据保证存在这样的序列）。

6. **`mttr_seconds`（MTTR 秒数）**：`t3_utc - t0_utc` 的整数秒数（B 提出、C 保留的口径，覆盖 A 初版的 `T3 - t_rb`），JSON 整数 `int`。

7. **请求错误率 `error_rate_bp` 与 P 级别 `p_level`**：
   - 统计窗口为闭区间 `[t0_utc, t3_utc]`（含两端正好等于 `t0_utc` 与 `t3_utc` 的请求）。
   - **只统计 `is_probe == "0"` 的真实业务请求**（C 终版修订，废止 B 含探针的分母口径；`is_probe == "1"` 的请求分子分母都不计入）。
   - `total_biz` = 上述有效区间内业务请求总数；`failed_biz` = 其中 `status_code >= 500`（整数比较，400/404 等不算服务端失败）的请求数。数据保证 `total_biz > 0`。
   - `error_rate_bp`：使用 `decimal.Decimal` 配合 `ROUND_HALF_UP`（四舍五入，半值向上进位）计算 `round_half_up(failed_biz * 10000 / total_biz)`，取整后的 JSON 整数 `int`（单位 bp）。
   - `p_level`：**用未四舍五入的精确比值交叉相乘判断**（不要拿四舍五入后的 `error_rate_bp` 去判级）：
     - 若 `failed_biz * 10000 >= total_biz * 500`（即精确错误率 `>= 5%`）→ `"P1"`；
     - 否则若 `failed_biz * 10000 >= total_biz * p2_bp`（即精确错误率 `>= 1%`）→ `"P2"`；
     - 否则（精确错误率 `< 1%`）→ `"P3"`。
     其中 `p2_bp` 取 **N-02 主文规定的 P2 分界比例（1%）按 `1% = 100 bp` 换算出的正确 bp 整数**（即 N-02 括号换算错误纠正后的正确值），不得使用 N-02 括号错值。
     注意：因为判级用精确交叉相乘、而 `error_rate_bp` 是四舍五入结果，完全可能出现 `error_rate_bp` 四舍五入后恰好等于 `p2_bp`、但精确比值 `< p2_bp` 从而判为 `"P3"` 的情况，这是符合规则的。

## 客观事实纠正规则

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。

- **权威原则**：以通知主文给出的规范参数（如 8 小时、1%、60 分钟）和客观换算定律为唯一权威，括号内换算注解的数值错误必须纠正；**主计算必须使用纠正后的正确换算值**（上文公式中的 `tz_offset_sec`、`p2_bp`、`backtrack_sec` 分别取纠正后的正确值，不得任选，也不得使用括号错值）。
- **本题适用的客观常量清单**：`1 分钟 = 60 秒`、`1 小时 = 60 分钟`、`1% = 100 bp`（即 1 bp = 0.01%），时区偏移 `UTC+8` 表示比 UTC 早 8 小时。业务约定参数本身（8 小时时差规则、1% 与 5% 比例阈值、60 分钟回溯时长等主文给定值）不是客观事实，不得改动。
- **交付登记表**：`out/corrections.csv` 固定两列 `ref_id,corrected_value`，恰好 3 行，`ref_id` 集合恰为 `{"N-01", "N-02", "N-03"}`，无重复 `ref_id`，行序不限。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 本地时间换算为 UTC 时需减去的正确秒数，十进制整数字符串 |
| `N-02` | 1% 对应的正确 bp 数，十进制整数字符串 |
| `N-03` | 60 分钟回溯窗口对应的正确秒数，十进制整数字符串 |

`corrected_value` 一律填**无正号、无前导零的十进制非负整数字符串**（如 `"0180"`、`"+60"` 之类带前导零或正号的写法均判格式不符；grader 要求候选单元格字符串精确等于期望字符串）。

## 交付物（out/）

请在 `out/` 下交付以下 4 个文件，**`out/` 下只交付以下 4 个文件，不留下多余文件**。CSV 使用 UTF-8 编码（grader 兼容带 BOM 的 UTF-8），按列名映射读取（接受列顺序不同）、按主键排序比对（接受行顺序不同，拒绝重复主键）；整数列写十进制整数、不带小数点或千分位。JSON 接受任意空白与键顺序，但键集合与值类型严格检查。

1. `out/incident.json`
   - **仅包含以下 8 个精确键**：
     - `t0_utc`（str）、`t_deploy_utc`（str）、`t_rb_utc`（str）、`t3_utc`（str）：`YYYY-MM-DDTHH:MM:SSZ` 格式字符串。
     - `mttr_seconds`（JSON int）：整数秒数，不能是布尔或浮点数。
     - `root_cause_deploy_id`（str）：根因部署的 `deploy_id`。
     - `error_rate_bp`（JSON int）：四舍五入后的 bp 整数，不能是布尔或浮点数。
     - `p_level`（str）：`"P1"`、`"P2"`、`"P3"` 之一。

2. `out/alerts_clean.csv`
   - 精确 4 列：`fingerprint, alert_count, first_seen_utc, last_seen_utc`。
   - 数据来源：**过滤无效告警之后**的有效告警集合，按 `fingerprint` 聚合：
     - `alert_count`：该指纹的有效告警条数（整数列，十进制正整数字符串）。
     - `first_seen_utc`：该指纹有效告警中的最早 `ts_utc`。
     - `last_seen_utc`：该指纹有效告警中的最晚 `ts_utc`。
   - 行主键为 `fingerprint`（不可重复）；没有任何有效告警的指纹不要出现在文件中。

3. `out/postmortem.md`
   - 必须使用如下**固定模板骨架**（尖括号占位处填入对应值，其余标题、表头、分隔行、首列名称和键名不得删改）：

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

     ## 原因分析与改进措施

     <在此自由撰写根因分析、影响范围与改进措施文字>
     ```

   - 说明：“grader 只提取上述表格的 4 行时间值和 3 条以 `- ` 开头的键值行做评分，其余复盘分析文字可自由撰写，但不得删改这些固定标题、表头和首列名称。”
   - grader 解析时会忽略行前后空白、容忍分隔行写成 `|---|---|` 或 `| --- | --- |` 等等价形式；提取出的 4 个时间值、`根因部署ID`、`P级别`、`MTTR秒数`（整数值）必须与同一份交付物 `incident.json` 中对应字段完全一致，并且与正确复盘结果一致。

4. `out/corrections.csv`
   - 两列：`ref_id,corrected_value`，恰好 3 行，满足上述客观事实纠正规则。
