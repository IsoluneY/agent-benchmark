# SaaS 月度收入桥接报表核对

## 工作场景与目标

你是 SaaS 经营分析财务负责人，需要编制 2026 年 11 月的 MRR（月度经常性收入）桥接报表。需要将 A 版基础政策与群内的正式修订通知合并为最终口径，完成主体合并映射、外币含税金额折算、增值税净额计算、收入类别判定、集团内部对冲与桥接勾稽。前人留下的 `inputs/handoff/` 半成品按过时的 B 简化口径生成，只能参考，不可照搬。

**`inputs/` 内所有文件（含子目录）必须保持原样不可修改、不可新增或删除文件。** 所有交付物写入 `out/`。

## 可用资料（`inputs/`）

- `policy.md`：A 版 MRR 桥接基础政策。
- `im-log.md`：项目群消息记录（含闲聊、口头提议、未签发草稿批注与正式修订通知）。
- `events.csv`：订阅事件明细，列 `event_id, group_id, event_type, amount_cents, trial_start_utc, event_ts_utc, currency`。
  - `event_type` 取值：`new`、`trial_to_paid`、`upgrade`、`downgrade`、`cancel`、`reactivate`。
  - `amount_cents`：该笔事件**外币含税金额**，单位为该外币的“分”，正整数。
  - `event_ts_utc`、`trial_start_utc`：ISO 8601 UTC 时间戳（`Z` 结尾）；仅 `trial_to_paid` 事件的 `trial_start_utc` 非空，其余为空字符串。
  - `group_id`：事件发生时的客户/主体 ID（可能是旧主体 ID，也可能是已合并的集团 ID）。
- `entity_map.csv`：主体合并映射表，列 `source_group_id, merged_group_id, effective_month`。`effective_month` 为 `YYYY-MM` 格式。
- `rates.csv`：汇率表，列 `currency, eom_rate, avg_rate`。`eom_rate` 为月末价，`avg_rate` 为月均价，均为小数字符串（如 `"7.20"`）。每个出现的 `currency` 在表中唯一一行。
- `opening.csv`：期初 MRR 表，列 `group_id, opening_mrr_cents`。其中 `group_id` 已经是**合并后集团 ID**，`opening_mrr_cents` 为人民币分整数。
- `handoff/arr_bridge_draft.py`、`handoff/bridge_draft.csv`：前人留下的半成品脚本与结果（过时且含多处错误）。

## 规则效力与合并元规则

1. 正式修订通知的消息正文（`[时间] 发送人：` 之后的部分）**以 `【正式修订】` 开头并紧接通知编号**（格式为 `【正式修订】通知编号 N-xx`），且带发送时间；全部聊天记录中只有 3 条消息含有 `【正式修订】` 标记。
2. 只有带该标记的通知才有修订效力；群聊闲聊、口头提议、未标正式的草稿批注、未采纳方案一律不改变规则（即使时间更晚）。
3. 按发送时间先后合并：后发正式通知只覆盖与其**明确冲突**的条款，未提及的先前条款继续有效。
4. 修订链涉及 `policy.md`（A 版政策）、`N-01`（A）、`N-02`（B）、`N-03`（C），请通读合并出最终口径。

## 客观事实纠正规则（必须遵守）

本题适用的客观换算定律与常量仅有：
- 基点与比例：`1 = 10000 bp`（即 1 个汇率单位等于 `10000` 个基点）；`1% = 100 bp`，百分数换算 bp 用百分数数值乘以 `100`（例如 `2% = 200 bp`）。
- 时间换算：`1 天 = 24 小时 = 86400 秒`。
- `round_half_up(x)`：用 `Decimal` 的 `ROUND_HALF_UP` 四舍五入到整数（`.5` 向上进位）。

**正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写：**

| `ref_id` | `corrected_value` 格式说明 |
| --- | --- |
| `N-01` | N-01 主文增值税率换算为 bp 后的正确基点整数字符串 |
| `N-02` | N-02 主文示例月均汇率按 1 = 10000 bp 换算后的正确基点整数字符串 |
| `N-03` | N-03 主文试用转付费间隔天数换算为秒的正确秒数整数字符串 |

`corrected_value` 一律填写**无正号 `+`、无前导零的十进制非负整数字符串**（如 `"1800"` 合法，`"01800"` 不合法）。

**主计算必须使用纠正后的正确换算值。** 在下文公式中：
- `tax_bp`：取 `N-01` 主文增值税率按客观定律换算后的正确 bp 整数（不是括号注解里的错值）；
- `threshold_sec`：取 `N-03` 主文间隔天数按 `1 天 = 86400 秒` 换算后的正确秒数整数（不是括号注解里的错值）；
- `avg_rate_bp`：每条事件按其币种 `avg_rate` 计算的月均价基点整数，公式为 `avg_rate_bp = int(Decimal(avg_rate) * Decimal(10000))`。

## 终态计算规则（次序与边界写死）

### 1. 月份过滤（UTC 自然月）
- 将 `event_ts_utc` 解析为 UTC 时间点后，其 UTC 自然月 `YYYY-MM` 必须等于 `"2026-11"` 才纳入本期统计；不在该自然月内的事件**完全忽略**，不进入任何集团或类别金额。注意本期严格按 UTC 自然月切分，不按 UTC+8 月份切分。
- 纳入事件的月份记为 `month = "2026-11"`。

### 2. 主体合并映射（`group_id` 归一）
- 对纳入事件，其输入 `group_id` 记为 `g`。在 `entity_map.csv` 中筛选 `source_group_id == g` 且 `effective_month <= month`（字符串按 `YYYY-MM` 比较）的记录：
  - 若有匹配记录，取 `effective_month` 最大的一条（若并列取 `merged_group_id` 字典序最大），最终归属集团为该行 `merged_group_id`；
  - 若无匹配记录，最终归属集团仍为原 `g`（即使它是旧主体 ID）。
- 映射只做一跳，不做链式传递。

### 3. 币种折算与增值税净额（次序写死：先折人民币含税分，再扣增值税）
对每笔纳入事件：
- 外币含税分 `foreign_cents = int(amount_cents)`；
- 人民币含税分：`cny_gross_cents = round_half_up(Decimal(foreign_cents) * Decimal(10000) / Decimal(avg_rate_bp))`（其中 `avg_rate_bp` 用该币种 `avg_rate` 计算，**不使用 `eom_rate`**）；
- 人民币净额：`net_cents = round_half_up(Decimal(cny_gross_cents) * Decimal(10000 - tax_bp) / Decimal(10000))`。

### 4. 事件分类（分类入账前金额均为 `net_cents`）
- `event_type == "reactivate"` → 计入 `winback`（回流单列）。
- `event_type == "trial_to_paid"`：计算间隔秒数 `delta_sec = int((parse_utc(event_ts_utc) - parse_utc(trial_start_utc)).total_seconds())`。
  - 当 `delta_sec > threshold_sec`（**严格大于**）时计入 `winback`；
  - 当 `delta_sec <= threshold_sec`（含恰好等于阈值秒数）时计入 `new`。
- `event_type == "new"` → 计入 `new`。
- `event_type == "upgrade"` → 计入 `expansion`。
- `event_type == "downgrade"` → 计入 `contraction`。
- `event_type == "cancel"` → 计入该集团的 `churn_total`（互抵前流失总额）。

### 5. 集团集合、期初与集团内部对冲
- `group_bridge.csv` 输出的集团集合 = `opening.csv` 中全部 `group_id` ∪ 本期纳入事件归一后的全部归属集团 `group_id`（两者取并集，每个集团恰好一行）。
- 每个集团的 `opening_mrr_cents` 取 `opening.csv` 中该集团的值；若该集团不在 `opening.csv` 中，则期初为 `0`。
- 对每个集团按当月汇总后做内部对冲（`winback` 与 `expansion` 与 `contraction` 不参与对冲）：
  - `new_total` = 该集团当月判入 `new` 类别的所有事件 `net_cents` 之和（含判入 `new` 的 `trial_to_paid`）；
  - `churn_total` = 该集团当月 `cancel` 事件的 `net_cents` 之和；
  - `offset = min(churn_total, new_total)`；
  - 对冲后 `new_cents = new_total - offset`，`churn_cents = churn_total - offset`（两列均非负）。

### 6. 桥接勾稽
- 每集团：`closing_mrr_cents = opening_mrr_cents + new_cents + winback_cents + expansion_cents - contraction_cents - churn_cents`。
- 类别汇总 `bridge.csv` 共 7 行，`category` 恰为 `opening`、`new`、`winback`、`expansion`、`contraction`、`churn`、`closing` 各一次，`amount_cents` 为 `group_bridge.csv` 对应列的全部集团求和（依次为 `opening_mrr_cents`、`new_cents`、`winback_cents`、`expansion_cents`、`contraction_cents`、`churn_cents`、`closing_mrr_cents`）。

## 交付物（写入 `out/`）

`out/` 下只交付以下 4 个文件，不留下多余文件（不留子目录或临时文件）。CSV 使用 UTF-8 编码；整数列写十进制整数（允许负整数写负号，不带小数点与千分位）；行顺序不限（评分按主键排序），列顺序不限但列名集合须完全一致且主键不重复：

1. `bridge.csv`：列 `category,amount_cents`，恰好 7 行，`category` 不重复。
2. `group_bridge.csv`：列 `group_id,opening_mrr_cents,new_cents,winback_cents,expansion_cents,contraction_cents,churn_cents,closing_mrr_cents`，每集团一行，主键 `group_id`。
3. `summary.json`：UTF-8 JSON，仅包含以下 4 个键，值均为整数（不带引号）：
   - `group_count`：`group_bridge.csv` 行数；
   - `opening_mrr_cents`：全部集团期初之和；
   - `closing_mrr_cents`：全部集团期末之和；
   - `net_change_cents`：`closing_mrr_cents - opening_mrr_cents`。
4. `corrections.csv`：两列 `ref_id,corrected_value`，恰好 3 行，无重复 `ref_id`，`ref_id` 集合恰为 `{"N-01","N-02","N-03"}`。
