# 季度渠道返利清算

## 工作场景与目标

你是渠道财务清算负责人。2026 年 11 月结算季度即将关账，需要结合 A 版基础制度与群内的正式修订通知，重建合并后的返利规则，把终态规则编码为声明式 DSL，对经销商季度回款、退货冲减、贴息扣减、超额累进返利与封顶进行清算，并逐笔给出订单纳入审计结果。前人留下的 `inputs/handoff/` 半成品口径过时且有错，只能参考，不可照搬。

**`inputs/` 内所有文件（含子目录）必须保持原样不可修改、不可新增或删除文件。** 所有交付物写入 `out/`。

## 可用资料（`inputs/`）

- `policy.md`：A 版渠道返利基础制度（超额累进档位金额边界、发货日集团归属原则、A 版 100% 退货冲减、A 版统一封顶等）。
- `im-log.md`：渠道政策沟通群聊天记录（含闲聊、口头提议、未签发草稿与正式修订通知）。
- `dealers.csv`：经销商主数据，列 `dealer_id, tier, region, group_id`。`tier` 为 `A`/`B`/`C`；`region` 为 `east`（华东）或其他字符串（非华东）；`group_id` 为原归属集团。
- `group_change.csv`：集团变更记录，列 `dealer_id, new_group_id, effective_date`（`YYYY-MM-DD` 日期，北京时间日期）。可能为空，也可能同一经销商有多条记录。
- `orders.csv`：订单记录，列 `order_id, dealer_id, status, ordered_at, shipped_at, gross_cents, refund_cents, subsidy_cents`。金额列均为十进制整数（单位：分），时间均为带时区的 ISO 8601 字符串（`+08:00`）。`gross_cents` 为回款金额，`refund_cents` 为该订单退货金额，`subsidy_cents` 为银行贴息挂牌参考额（**仅作背景参考，贴息扣减按下方 N-02 比例公式计算，不直接扣减本列**）。
- `dsl_spec.md`：`rebate_rules.json` 的固定 schema、字段类型、枚举、公式与求值顺序规范。
- `handoff/rebate_draft.py`、`handoff/draft.csv`：前任留下的半成品脚本与旧口径结果。

## 规则效力与合并元规则

1. 正式修订通知的消息正文（`[时间] 发送人：` 之后的部分）**以 `【正式修订】` 开头并紧接通知编号**（格式为 `【正式修订】通知编号 N-xx`），且带发送时间；全部聊天记录中只有 3 条消息含有 `【正式修订】` 标记。
2. 只有满足上述标记的消息才有修订效力；群聊闲聊、口头提议、未标正式的草稿批注、未采纳方案**一律不改变规则**（即使时间更晚）。
3. 按发送时间先后合并：后发正式通知只覆盖与其**明确冲突**的条款；未被提及或未明确冲突的先前条款继续有效。
4. 修订链涉及 `policy.md`（A 版制度）、`N-01`、`N-02`、`N-03`。请自行通读并按时间合并出最终口径。

## 客观事实纠正规则（必须遵守）

本题适用的客观换算定律与常量仅有：
- 百分比与基点：`1% = 100 bp`，`1 bp = 0.0001 = 1/10000`（即百分数数值乘以 `100` 得到 bp 数；例如 `2% = 200 bp`、`0.5% = 50 bp`）。
- 比例与小数：`80%` 这类百分比写成小数或 bp 时按上述通式换算。
- 金额单位与四舍五入：金额以分为单位，`round_half_up(x)` 表示用 `Decimal` 的 `ROUND_HALF_UP` 将 `x` 四舍五入到整数（`.5` 向上进位）。

**正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写：**

| `ref_id` | `corrected_value` 格式说明 |
| --- | --- |
| `N-01` | 第三档费率按主文比例换算为 bp 后的正确基点整数字符串 |
| `N-02` | 贴息扣减比例按主文比例换算为 bp 后的正确基点整数字符串 |
| `N-03` | 退货冲减比例按主文比例换算为 bp 后的正确基点整数字符串 |

`corrected_value` 一律填写**无正号 `+`、无前导零的十进制非负整数字符串**（例如 `"180"` 合法，`"0180"`、`"+180"` 均不合法）。

**主计算必须使用纠正后的正确换算值，不得使用括号里的错误数值。** 在下文公式中：
- `r3_bp`：取 `N-01` 主文第三档比例按客观定律换算后的正确 bp 整数；
- `sub_bp`：取 `N-02` 主文贴息扣减比例按客观定律换算后的正确 bp 整数；
- `ret_bp`：取 `N-03` 主文退货冲减比例按客观定律换算后的正确 bp 整数。

## 终态计算规则（已给出合并后公式，判定细节以此为准）

### 1. 订单纳入与排除原因（`order_audit.csv`）

对 `orders.csv` 中**每一行**订单（共 `N` 行，输出也恰好 `N` 行，`order_id` 不重复）判定：
- `included`：仅当 `status == "delivered"` **且** `shipped_at`（按带时区时间点比较）落在半开区间 `[2026-11-01T00:00:00+08:00, 2026-12-01T00:00:00+08:00)`（含 11-01 零点，不含 12-01 零点）时为 `"true"`，否则为 `"false"`。注意订单纳入看 `shipped_at` 而非 `ordered_at`。
- `exclude_reason`：`included == "true"` 时为空字符串 `""`；若 `included == "false"`，按以下优先级取原因码：先判 `status != "delivered"` 则填 `"not_delivered"`（即使同时也超出时间窗也填此码），否则（即状态是 `delivered` 但时间窗外）填 `"outside_window"`。
- `counted_basis_cents`：计入前贡献整数分——若 `included == "true"`，等于该订单原始 `gross_cents`（整数分）；若 `included == "false"`，等于 `0`。

### 2. 集团归属（`settlement.csv` 的 `group_id`）

- 单条订单按**发货日期**（`shipped_at` 换算到北京时区 `+08:00` 后的日期 `YYYY-MM-DD`）归属集团：在 `group_change.csv` 中查找该 `dealer_id` 且 `effective_date <= 发货日期` 的记录，取 `effective_date` 最大（若并列取 `new_group_id` 字典序最大）的一条，其 `new_group_id` 即为归属集团；无匹配记录则用 `dealers.csv` 的原 `group_id`。
- `settlement.csv` 中每个经销商一行，`group_id` 取该经销商全部计入订单按上述规则归属集团的共同值（数据保证同一经销商的所有计入订单归属同一集团）；若该经销商无任何计入订单，则取该经销商在 `2026-11-30` 按上述规则解析出的集团。

### 3. 经销商清算 5 步伪代码（次序写死，不可调换）

对 `dealers.csv` 中每个经销商独立计算（整数分运算，除法用 `Decimal`）：

```text
1. eligible = 该经销商所有 included == "true" 的订单
2. gross_sum = sum(o.gross_cents for o in eligible); refund_sum = sum(o.refund_cents for o in eligible)
3. net_after_return = max(0, gross_sum - round_half_up(Decimal(refund_sum) * ret_bp / Decimal(10000)))
4. sub_bp_eff = sub_bp if region == "east" else 0; basis_cents = max(0, net_after_return - round_half_up(Decimal(net_after_return) * sub_bp_eff / Decimal(10000)))
5. 超额累进与封顶：seg1 = min(basis_cents, 100000000)；seg2 = max(0, min(basis_cents, 300000000) - 100000000)；seg3 = max(0, basis_cents - 300000000)；rebate_before_cap_cents = round_half_up((seg1*200 + seg2*400 + seg3*r3_bp) / 10000)；若 tier == "A" 则 rebate_cents = min(rebate_before_cap_cents, 10000000)，否则 rebate_cents = rebate_before_cap_cents；capped = "true" 当且仅当 tier == "A" 且 rebate_before_cap_cents > 10000000，否则为 "false"
```

补充说明：
- 上述公式中 `seg1, seg2, seg3` 均为整数分，与 `Decimal` 整数系数相乘后除以 `10000` 再一次性 `round_half_up`（注意是对三项之和整体做一次 `round_half_up`，不是分段各自四舍五入后再相加）。
- `capped` 是字符串 `"true"` 或 `"false"`。即使 `rebate_before_cap_cents` 恰好等于 `10000000`（未被压降），`capped` 也为 `"false"`。

## 声明式规则交付

除下列公开输入计算产物外，还必须交付 `out/rebate_rules.json`。严格遵循 `inputs/dsl_spec.md` 的固定 schema，将上述合并后的终态规则编码为 JSON；不得提交 Python 表达式、SQL、公式字符串或针对具体经销商/订单的查表答案。评分器会独立执行该 DSL，并同时检查：其结构合法、在公开输入上的重算与全部公开产物完全一致、在未公开的新经销商及边界组合输入上的重算正确。因此只对公开输入硬编码计算结果无法通过。

## 交付物（写入 `out/`）

`out/` 下只交付以下 5 个文件，不留下多余文件（也不要留子目录、临时脚本或缓存文件）。所有 CSV 使用 UTF-8 编码、标准逗号分隔；整数列写十进制整数，不带小数点、不带千分位逗号；行顺序不限（评分按主键排序），列顺序不限但列名集合必须与下方完全一致且不得重复主键：

1. `settlement.csv`（每个经销商一行，共 `len(dealers.csv)` 行，主键 `dealer_id`）
   列：`dealer_id,group_id,tier,basis_cents,rebate_before_cap_cents,rebate_cents,capped`
2. `order_audit.csv`（每笔输入订单一行，主键 `order_id`）
   列：`order_id,included,exclude_reason,counted_basis_cents`
3. `summary.json`（UTF-8 JSON，仅包含以下 4 个键，值均为整数或字符串列表）
   - `dealer_count`：整数，`settlement.csv` 行数；
   - `total_basis_cents`：整数，`settlement.csv` 中 `basis_cents` 之和；
   - `total_rebate_cents`：整数，`settlement.csv` 中 `rebate_cents` 之和；
   - `capped_dealer_ids`：字符串列表，`settlement.csv` 中 `capped == "true"` 的 `dealer_id` 升序排列。
4. `corrections.csv`（两列 `ref_id,corrected_value`，恰好 3 行，无重复 `ref_id`，`ref_id` 集合恰为 `{"N-01","N-02","N-03"}`）。
5. `rebate_rules.json`：符合 `inputs/dsl_spec.md` 固定 schema 的声明式终态规则对象，键顺序不限；不得增加额外键。
