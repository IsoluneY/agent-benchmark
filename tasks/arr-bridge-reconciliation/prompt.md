# SaaS 月度收入桥接：事件溯源重放与撤回核对

## 工作场景与目标

你是 SaaS 经营分析财务负责人，需要编制 2026 年 11 月 MRR（月度经常性收入）桥接报表。收入桥接不再是静态分类求和：必须按顺序重放事件流到月末 checkpoint，处理幂等重发、全部/部分撤回、无效撤回与正负补偿调整，再执行主体映射、集团内部对冲与桥接勾稽。请合并 A/B/C 正式修订规则；`inputs/handoff/` 的半成品采用过时静态口径，只能参考，不可照搬。

**`inputs/` 内所有文件（含子目录）必须保持原样，不可修改、新增或删除。所有交付物写入 `out/`。**

## 可用资料（inputs/）

- `policy.md`：A 版 MRR 桥接基础政策与字段说明。
- `im-log.md`：项目群消息，含闲聊、口头提议、未签发草稿批注和正式修订通知。
- `events.csv`：事件流，精确列为 `event_id,dedup_key,entity_id,event_type,amount_cents,currency,ts_utc,trial_start_utc,target_event_id,reversal_kind`。
  - `event_type` 枚举：`new,trial_to_paid,upgrade,downgrade,cancel,reactivate,reversal,compensation`。
  - 普通业务事件（前 6 类）`amount_cents` 为外币含税分正整数；`compensation` 为独立调整，金额可正可负；partial reversal 的金额为待撤回外币含税分正数；full reversal 忽略金额。
  - `ts_utc`、`trial_start_utc` 为 ISO 8601 UTC 时间戳；仅 `trial_to_paid` 要求 trial_start 非空。
  - reversal 的 `target_event_id` 指向目标，`reversal_kind` 为 `full` 或 `partial`；其他事件这两列为空。partial reversal 的 `currency` 与目标事件一致。
- `entity_map.csv`：列 `source_group_id,merged_group_id,effective_month`，主体合并映射；生效月为 `YYYY-MM`。
- `rates.csv`：列 `currency,eom_rate,avg_rate`，每币种一行；本期使用月均汇率，不使用月末汇率。
- `opening.csv`：列 `group_id,opening_mrr_cents`，已按合并后集团列示人民币分期初 MRR。
- `handoff/arr_bridge_draft.py,handoff/bridge_draft.csv,handoff/README.txt`：过时静态半成品，含旧分类、错汇率/税率、未去重和未重放撤回等错误。

## 规则效力与合并元规则

正式通知正文以 `【正式修订】通知编号 N-xx` 开头并带发送时间；只有该标记有修订效力。按发送时间先后合并，后发正式通知只覆盖明确冲突条款，未提及的先前条款继续有效。群聊闲聊、口头提议、未标正式草稿和未采纳方案不改变规则。修订链为 `policy.md`（A 版）→ N-01（A）→ N-02（B）→ N-03（C）。

## 客观事实纠正规则

本题客观定律：`1=10000 bp`；`1%=100 bp`，百分数数值乘 100 得 bp；`1 天=24 小时=86400 秒`；`round_half_up(x)` 使用 `Decimal` 的 `ROUND_HALF_UP` 舍入到整数。

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行：

| ref_id | corrected_value 格式说明 |
|---|---|
| N-01 | 主文增值税率对应的正确 bp 整数字符串 |
| N-02 | 主文示例月均汇率按 1=10000 bp 对应的正确基点整数字符串 |
| N-03 | 主文试用转付费间隔天数对应的正确秒数整数字符串 |

`corrected_value` 为无正号、无前导零的十进制非负整数字符串。主计算必须使用纠正值：`tax_bp` 取 N-01 主文税率的正确 bp；`avg_rate_bp=int(Decimal(avg_rate)*10000)`；`threshold_sec` 取 N-03 主文天数的正确秒数。

## 终态事件重放规则（全部顺序敏感）

### 1. Checkpoint 与期间边界

- checkpoint 为 `"2026-12-01T00:00:00Z"`。**先过滤**，只保留 `ts_utc < checkpoint` 的事件进入后续去重；checkpoint 及之后的事件完全不影响本期，包括其对 checkpoint 前事件的撤回，也不进入 rejected。
- 本期变动只重放去重后满足 `2026-11-01T00:00:00Z <= ts_utc < checkpoint` 的事件，即 `[月初,checkpoint)`。
- 月初之前的事件仅作历史，不进入本期任何金额，也不建立可撤回的已重放目标。原始事件流中存在该 event_id 可用于区分“目标存在”与“未知目标”，但撤回目标必须本身在 `[月初,checkpoint)` 且已按处理序重放，否则无效。

### 2. 幂等去重

对 checkpoint 前事件按 `dedup_key` 分组，同 key 视为同一事件重复投递，只保留 `(ts_utc,event_id)` 升序最小的一条，即最早 ts，并列时 event_id 字典序最小。其余直接忽略：不进入 rejected，不影响金额或集团集合，也不能作为已重放目标。

### 3. 重放顺序

去重后，本期事件按 `(ts_utc,event_id)` 升序逐条处理。撤回只能影响处理序早于它的目标；目标虽在期间内但尚未轮到，也属于无效撤回。

### 4. 净额预处理（先折人民币含税分，再扣税）

普通业务事件、compensation、partial reversal 均按同一公式处理各自 `amount_cents` 与 `currency`；full reversal 不折算自身金额：

- `avg_rate_bp = int(Decimal(avg_rate)*Decimal(10000))`；
- `cny_gross_cents = round_half_up(Decimal(foreign_cents)*10000/avg_rate_bp)`；
- `net_cents = round_half_up(Decimal(cny_gross_cents)*(10000-tax_bp)/10000)`。

compensation 带符号应用同一公式，正数增加 adjustment，负数减少 adjustment。不得改用 eom_rate，不得颠倒折算与扣税次序。

### 5. 普通事件分类

- `reactivate -> winback`；
- `trial_to_paid`：`delta_sec=int(event_ts-trial_start 的秒数)`，严格 `delta_sec>threshold_sec` 时归 winback，否则（含恰好等于）归 new；
- `new -> new`；`upgrade -> expansion`；`downgrade -> contraction`；`cancel -> churn`；
- `compensation -> adjustment`（带符号）。

每条普通业务事件保存 `remaining_net_cents`，初始为自身净额，用于后续撤回；reversal 与 compensation 不可作为撤回目标。

### 6. 撤回语义与 rejected 优先级

reversal 按以下优先级依次判定，**先到先得，只写一个 reason**：

1. `unknown_target`：`target_event_id` 在原始事件流中不存在；
2. `invalid_target_type`：目标存在但不是普通业务事件，即目标是 reversal 或 compensation；
3. `out_of_period_target`：目标未在本期重放，包括目标在月初前/checkpoint 后、目标是被忽略的重复投递、或目标尚未轮到处理；
4. `amount_exceeds_remaining`：partial 撤回折算净额不满足 `0 < 撤回净额 <= 目标remaining_net_cents`。超过剩余、目标已为 0 或金额非正均归此原因。

无效 reversal 写入 `rejected_events.csv`，不改变任何金额。full 不校验自身 amount，生效时撤回目标全部 `remaining_net_cents`；partial 生效时撤回其折算净额。生效撤回从**目标所属集团、目标所属类别**冲减对应金额（撤回 new 冲减 new，撤回 cancel 冲减 churn，依此类推），并同步扣减目标 remaining。不得把撤回另记 adjustment，也不得撤回 compensation/reversal。类别冲减在集团对冲前完成；若类别总额不为正，仍按原值参与后续规则，不擅自归零。

### 7. 集团归属与对冲

- entity 归一沿用 rev1：筛选 `source_group_id==entity_id` 且 `effective_month<="2026-11"` 的映射，取生效月最新者；同月并列取 merged_group_id 字典序最大；无匹配保留原 entity_id。只映射一跳，不链式传递；12 月才生效的映射本期不用。
- 集团集合为 opening 中全部集团，与本期实际重放的普通业务/compensation 事件归一后的集团之并集。被忽略重复、无效 reversal 不新增集团；未出现 opening 的集团期初为 0。
- 全部事件重放完成后才按 group 汇总，再执行内部对冲：仅当 `churn_total>0` 且 `new_total>0` 时，`offset=min(churn_total,new_total)`；否则 `offset=0`。`new=new_total-offset`，`churn=churn_total-offset`。winback、expansion、contraction、adjustment 不参与对冲。

### 8. 桥接勾稽

每集团与类别汇总均满足：

`closing = opening + new + winback + expansion + adjustment - contraction - churn`

其中 adjustment 带符号相加；new/churn 使用对冲后的值。

## 交付物（out/）

**`out/` 下只交付以下 5 个文件，不留下多余文件或子目录。** CSV 为 UTF-8（兼容 BOM），列顺序不限、行顺序不限（按主键排序，拒绝重复主键）；整数列为十进制整数，可有负号，不写小数点或千分位。JSON 接受任意空白、键序与 BOM，但键集合和类型严格检查。

1. `bridge.csv`：列 `category,amount_cents`，恰好 8 行，category 各一次：`opening,new,winback,expansion,contraction,churn,adjustment,closing`。
2. `group_bridge.csv`：精确列 `group_id,opening_mrr_cents,new_cents,winback_cents,expansion_cents,contraction_cents,churn_cents,adjustment_cents,closing_mrr_cents`，每集团一行，主键 group_id。
3. `rejected_events.csv`：精确列 `event_id,reason`，每条无效 reversal 一行，主键 event_id；reason 只能为 `unknown_target,invalid_target_type,out_of_period_target,amount_exceeds_remaining`。无 rejected 时也必须写表头。
4. `summary.json`：仅含 5 个键，全部 JSON int（不能为 bool/float）：
   - `group_count`：集团行数；
   - `opening_mrr_cents`：期初合计；
   - `closing_mrr_cents`：期末合计；
   - `net_change_cents`：closing-opening；
   - `rejected_count`：rejected_events.csv 行数。
5. `corrections.csv`：列 `ref_id,corrected_value`，恰好 3 行，无重复 ref_id，集合恰为 `{"N-01","N-02","N-03"}`。
