# 教培消课台账重建与退费清算

## 工作场景与目标

你是教培机构教务结算负责人。请基于 A 版消课与退费制度及群内正式修订通知，重建学员消课台账（精确到“半课时”整数单位），把终态规则编码为声明式 DSL，并分别生成已批准退费清算表与待审批退费预估表。前人留下的 `inputs/handoff/` 半成品按过时的 B 口径且有去重错误，只能参考，不可照搬。

**`inputs/` 内所有文件（含子目录）必须保持原样不可修改、不可新增或删除文件。** 所有交付物写入 `out/`。

## 可用资料（`inputs/`）

- `policy.md`：A 版消课与退费制度（去重规则、扣课与退费基础口径）。
- `im-log.md`：政策沟通群聊天记录（含闲聊、口头提议、未签发草稿与正式修订通知）。
- `students.csv`：学员课包主数据，列 `student_id, package_id, purchased_total_half, gift_total_half, paid_cents`。
  - `purchased_total_half`、`gift_total_half`：购买课时总数与赠送课时总数，均以**半课时**为单位的整数（如 20 课时 = 40）。所有学员 `purchased_total_half > 0`。
  - `paid_cents`：课包实付金额（分，整数，不含附加服务费）。
- `packages.csv`：课包附加服务费表，列 `package_id, service_fee_yuan`（整数元）。`students.csv` 中每个 `package_id` 在此唯一出现一次。
- `checkins.csv`：打卡记录，约 1500 行，列 `checkin_id, student_id, lesson_id, checkin_time, lesson_type, teacher_signed, leave_advance_min, leave_type, proof_no`。
  - `checkin_time`：ISO 8601 带时区时间字符串（`+08:00`）。`checkin_id` 全局唯一。
  - `lesson_type`：`normal`（正常课）、`trial`（试听）或 `leave`（请假）。
  - `teacher_signed`：字符串 `"true"` 或 `"false"`。
  - `leave_advance_min`：请假提前分钟数整数（非请假行恒为 `0`）。
  - `leave_type`：`"normal"`、`"sick"` 或 `""`（非请假行为 `""`）。
  - `proof_no`：请假凭证号字符串，可能为空或为仅含空白的字符串。
- `refunds.csv`：退费申请，列 `student_id, status`（`approved` 或 `pending`）。**数据保证每个 `student_id` 在 `refunds.csv` 中最多出现一行**；部分学员不在该表中（未申请退费）。
- `dsl_spec.md`：`refund_rules.json` 的固定 schema、类型、枚举与完整求值公式。
- `handoff/consumption_draft.py`、`handoff/consumption_draft.csv`：半成品脚本与旧结果。

## 规则效力与合并元规则

1. 正式修订通知的消息正文（`[时间] 发送人：` 之后的部分）**以 `【正式修订】` 开头并紧接通知编号**（格式为 `【正式修订】通知编号 N-xx`），且带发送时间；全部聊天记录中只有 3 条消息含有 `【正式修订】` 标记。
2. 只有带该标记的通知才有修订效力；闲聊、口头提议、未标正式的草稿批注、未采纳提议一律不改变规则（即使时间更晚）。
3. 按发送时间先后合并：后发正式通知只覆盖与其**明确冲突**的条款，未提及的先前条款继续有效。
4. 修订链涉及 `policy.md`（A 版）、`N-01`（A）、`N-02`（B）、`N-03`（C），请通读合并出最终口径。

## 客观事实纠正规则（必须遵守）

本题适用的客观换算定律与常量仅有：
- 货币与比例单位：`1 元 = 100 分`；`1% = 100 bp`，`1 bp = 0.0001 = 1/10000`（百分数换算 bp：百分数数值乘 `100`，例如 `2% = 200 bp`）。
- 时间与课时单位：`1 小时 = 60 分钟`；`1 课时 = 2 个半课时`（半单位）。
- `round_half_up(x)`：用 `Decimal` 的 `ROUND_HALF_UP` 四舍五入到整数（`.5` 向上进位）。

**正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，不要添加其他行。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写：**

| `ref_id` | `corrected_value` 格式说明 |
| --- | --- |
| `N-01` | 1 元对应的正确分数整数字符串 |
| `N-02` | 违约金比例按主文百分比换算为 bp 后的正确基点整数字符串 |
| `N-03` | 不扣课的提前时长按主文小时数换算为分钟后的正确分钟数整数字符串 |

`corrected_value` 一律填写**无正号 `+`、无前导零的十进制非负整数字符串**（如 `"180"` 合法，`"0180"` 不合法）。

**主计算必须使用纠正后的正确换算值。** 在下文规则中：
- `threshold_min`：取 `N-03` 主文“不扣课的提前小时数”按 `1 小时 = 60 分钟` 换算后的正确分钟整数（不是括号注解里的错值）；
- `pen_bp`：取 `N-02` 主文违约金百分比按客观定律换算后的正确 bp 整数（不是括号注解里的错值）。

## 终态计算规则（全整数半课时运算）

### 1. 打卡去重与有效记录认定
1. 按 `(student_id, lesson_id)` 对 `checkins.csv` 分组（注意跨学员同一 `lesson_id` 不合并）。
2. 每组内先筛选 `teacher_signed == "true"` 的记录：若非空则在该子集中选，若为空则在全组记录中选。
3. 选中规则：按 `checkin_time` 解析为时间点后取**最早**一条；若仍并列，取 `checkin_id` **字典序最小**的一条。
4. 胜出记录即该 `(student_id, lesson_id)` 的唯一有效记录。若胜出记录的 `teacher_signed != "true"`（即该组没有任何已签退记录），则该条扣课量记为 `0`。

### 2. 单条胜出记录扣课量 `d`（单位：半课时）
仅当胜出记录 `teacher_signed == "true"` 时按 `lesson_type` 计算（否则 `d = 0`）：
- `lesson_type == "trial"`：`d = 0`。
- `lesson_type == "normal"`：`d = 2`。
- `lesson_type == "leave"`：
  - 若 `leave_advance_min >= threshold_min`（含恰好等于 `threshold_min`）：`d = 0`；
  - 若 `leave_advance_min < threshold_min`（临时请假）：
    - 当 `leave_type == "sick"` 且 `proof_no.strip() != ""`（病假且凭证号去空白后非空）时病假豁免，`d = 0`；
    - 其他情况（普通请假、病假但凭证号为空或纯空白等）：`d = 1`。

### 3. 扣课池消耗顺序（先买后赠 + 时间顺序逐条消耗）
- 每个学员的购买池初始为 `purchased_total_half`，赠送池初始为 `gift_total_half`。
- 将该学员所有去重胜出记录按 `(checkin_time 时间点, checkin_id 字典序)` **升序**逐条处理（包括 `d = 0` 的记录，顺序不影响但口径统一）：
  - 对当前记录扣课量 `d`：`take_p = min(rem_p, d)`，`rem_p -= take_p`；剩余待扣 `rest = d - take_p`，`take_g = min(rem_g, rest)`，`rem_g -= take_g`。
  - 若该记录为 `lesson_type == "leave"` 且 `teacher_signed == "true"`，则把本条实际扣减的 `take_p + take_g` 计入 `leave_deduct_half`（正常课 `normal` 的扣减**不计入** `leave_deduct_half`，只计入 `used_purchased_half` / `used_gift_half`）。
- 输入数据保证每个学员累计扣减不超过购买+赠送总半单位数，不会扣穿池子（剩余池均 `>= 0`）。
- 字段汇总定义：
  - `used_purchased_half`：购买池累计消耗半单位数（含 `normal` 与 `leave`）；
  - `used_gift_half`：赠送池累计消耗半单位数（含 `normal` 与 `leave`）；
  - `remaining_purchased_half = purchased_total_half - used_purchased_half`；
  - `remaining_gift_half = gift_total_half - used_gift_half`。

### 4. 单价与退费金额计算
对学员 `s`：
- `service_fee_cents = service_fee_yuan * 100`（`service_fee_yuan` 取 `packages.csv` 对应课包整数元）；
- `total_paid_cents = paid_cents + service_fee_cents`；
- `half_price_cents = round_half_up(Decimal(total_paid_cents) / Decimal(purchased_total_half))`（按购买半单位总数摊分，赠送不摊薄）；
- `refund_before_penalty_cents = remaining_purchased_half * half_price_cents`；
- 违约金触发条件（纯整数交叉相乘，严格超过 80%）：`used_purchased_half * 5 > purchased_total_half * 4`；
  - 触发时：`penalty_cents = round_half_up(Decimal(refund_before_penalty_cents) * Decimal(pen_bp) / Decimal(10000))`；
  - 未触发时（含恰好等于 80%）：`penalty_cents = 0`；
- `refund_cents = refund_before_penalty_cents - penalty_cents`。

## 声明式规则交付

还必须交付 `out/refund_rules.json`，严格按照 `inputs/dsl_spec.md` 的固定 schema 编码合并后的全部终态规则。不得使用自由表达式、代码片段或学员级答案表。评分器将独立执行 DSL，并校验其 schema、公开输入重算与候选全部公开产物的一致性，以及在未公开新学员与边界组合上的正确性；只硬算公开输入不能通过。

## 交付物（写入 `out/`）

`out/` 下只交付以下 6 个文件，不留下多余文件（不留子目录、缓存或临时文件）。CSV 使用 UTF-8 编码；整数列写十进制非负整数（不带小数点、千分位或正号）；行顺序不限（评分按主键 `student_id` 排序），列顺序不限但列名集合须完全一致且 `student_id` 不重复：

1. `consumption.csv`：**包含 `students.csv` 中全部学员**（无论是否有退费申请），每学员一行。
   列：`student_id,purchased_total_half,used_purchased_half,used_gift_half,leave_deduct_half,remaining_purchased_half,remaining_gift_half`
2. `refunds_approved.csv`：仅包含 `refunds.csv` 中 `status == "approved"` 的学员，每学员一行。
   列：`student_id,refund_before_penalty_cents,penalty_cents,refund_cents`
3. `refunds_pending.csv`：仅包含 `refunds.csv` 中 `status == "pending"` 的学员，每学员一行，金额按上述相同公式预估。
   列：`student_id,refund_before_penalty_cents,penalty_cents,refund_cents`
4. `summary.json`：UTF-8 JSON，仅包含以下 4 个键，值均为整数（不带引号）：
   - `approved_count`：`refunds_approved.csv` 行数；
   - `pending_count`：`refunds_pending.csv` 行数；
   - `total_refund_cents`：**仅** `refunds_approved.csv` 中 `refund_cents` 之和（不含 pending）；
   - `total_penalty_cents`：**仅** `refunds_approved.csv` 中 `penalty_cents` 之和（不含 pending）。
5. `corrections.csv`：两列 `ref_id,corrected_value`，恰好 3 行，无重复 `ref_id`，`ref_id` 集合恰为 `{"N-01","N-02","N-03"}`。
6. `refund_rules.json`：符合 `inputs/dsl_spec.md` 的固定 schema 声明式规则对象；JSON 键顺序不限，不得增加额外键。
