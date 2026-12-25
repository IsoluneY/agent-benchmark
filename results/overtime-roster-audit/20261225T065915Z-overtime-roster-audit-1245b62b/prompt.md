# 跨零点排班工时与加班费核算

你是人力资源薪酬组的核算审计工程师。11 月下旬的排班、打卡与补卡数据需要按最新有效制度核算工时、加班费与夜班固定津贴。期间群聊经历了多次正式修订，前人半成品仍沿用旧口径。请输出准确的薪酬明细、缺卡异常、汇总 JSON 与事实纠错表。

## 输入文件与只读要求

`inputs/` 目录内的所有文件（含子目录）**必须保持原样，不得修改、移动或删除**：

- `inputs/employees.csv`：员工主数据，列为 `employee_id,dept,hourly_rate_cents,comp_leave_balance_min`。
  - `hourly_rate_cents`：每时薪（单位分），**所有值均为 120 的倍数**；`comp_leave_balance_min`：可用调休余额分钟数（非负整数）。
- `inputs/shifts.csv`：排班表，列为 `shift_id,employee_id,sched_start,sched_end,day_type,planned_min`。
  - `sched_start`、`sched_end`：无时区本地日期时间字符串，格式 `"YYYY-MM-DD HH:MM"`，按 UTC+8 本地时间处理；跨零点班次的 `sched_end` 已写明正确的次日日期（无需猜测跨日）。`planned_min` 为整数排班分钟数，等于 `(sched_end - sched_start)` 的分钟数。
  - `day_type`：`workday`（对应 1.5 倍加班）、`weekend`（对应 2 倍）、`holiday`（对应 3 倍）。
- `inputs/punches.csv`：打卡记录，列为 `employee_id,shift_id,in_ts,out_ts`。时间格式同排班；`in_ts` 或 `out_ts` 可能为空字符串表示缺卡。同一 `(employee_id, shift_id)` 在 `punches.csv` 中至多一行，部分班次可能完全没有打卡行。
- `inputs/supplements.csv`：已通过审批的补卡单，列为 `request_id,employee_id,shift_id,approved_in,approved_out`。`approved_in` 与 `approved_out` 均为非空有效本地时间字符串；同一班次若有多条补卡单，按 `request_id` 字典序最小者生效。
- `inputs/policy.md`：基础制度（A 基线规则全文，含 A 旧夜班折算公式说明）。
- `inputs/im-log.md`：IM 群聊记录（正式修订、草案、未采纳提议与闲聊）。
- `inputs/handoff/`：前人留下的半成品与说明（按过时 A 或 A+B 混合口径生成，另有基础错误）。仅供参考，不可照搬，不要修改。

## 效力与合并元规则

1. 正式修订通知必须**以 `【正式修订】` 开头（本题形如 `【正式修订 N-01】`、`【正式修订 N-02】`、`【正式修订 N-03】`）**，并带发送时间与通知编号。只有带该标记的通知有修订效力。
2. 按发送时间先后合并：后发正式通知**只覆盖与其明确冲突的条款**，未提及的先前条款继续有效。
3. 群聊闲聊、口头提议、未标正式的个人建议、`【修订草案】` 等草稿批注均不改变规则。

## 客观定律常量与事实纠错规则

本题适用的客观换算定律：1 分钟 = 60 秒；10 分钟 = 600 秒；15 分钟 = 900 秒；30 分钟 = 1800 秒；1 小时 = 60 分钟。业务约定参数本身（豁免分钟数取多少、夜班门槛多少分钟、津贴多少分）不是客观换算错误，不得改动。

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（各通知的主文参数均正确），请找出并纠正，不要添加其他行。交付 `out/corrections.csv`，固定两列 `ref_id,corrected_value`，恰好 3 行（行序不限）。`corrected_value` 一律填**无正号、无前导零的十进制非负整数字符串**（例如格式形如 `"600"`，不能带前导零如 `"0900"`，不能带单位或小数点）。按下表规定格式填写（只给单位/格式，不给数值答案）：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 该通知主文迟到豁免分钟数换算成秒后的正确秒数整数字符串 |
| `N-02` | 该通知主文迟到豁免分钟数换算成秒后的正确秒数整数字符串 |
| `N-03` | 该通知主文提前打卡上限分钟数换算成秒后的正确秒数整数字符串 |

注意：`N-01` 和 `N-02` 的豁免时长后来均被后续通知修改，但括号换算注解本身的客观错误仍须登记；主计算则必须使用合并后的终态规则参数与正确换算值。

## 最终工时与薪酬规则

通用约定：所有时间字符串解析为本地时间后按分钟精度做差；本题输入时间均为整分钟（秒和微秒为 0）。补卡单优先于打卡记录（即使打卡记录齐全，只要有有效补卡单就用补卡时间）。

15 行确定性伪代码：

```text
1. 按 (employee_id, shift_id) 索引 punches；supplements 按 request_id 升序排序后同键取第一条生效补卡单。
2. 对某员工的某班次：若有生效补卡单，取 (in_s, out_s) = (approved_in, approved_out)；否则取打卡 (in_ts, out_ts)（无打卡行则视为空）。
3. 若 in_s 或 out_s 为空字符串：在 exceptions 记录 (employee_id, shift_id, "missing_punch")，该班次对常规/加班/夜班津贴贡献均为 0，跳到下一班次。
4. 将 sched_start、sched_end、in_s、out_s 解析为 datetime（格式 "%Y-%m-%d %H:%M"），planned_min 取整数列值。
5. 若 in_t >= sched_start：late_min = 整分钟差(in_t - sched_start)；若 late_min <= 10 则 start_eff = sched_start，否则 start_eff = in_t。
6. 若 in_t < sched_start（提前打卡）：start_eff = max(in_t, sched_start - timedelta(seconds=early_cap_sec))，其中 early_cap_sec 取主文 30 分钟的正确秒数 1800。
7. 令 end_eff = out_t；work_min = max(0, 整分钟差(end_eff - start_eff))。
8. 该班次常规分钟 = min(work_min, planned_min)，加班分钟 = max(0, work_min - planned_min)。
9. 按 day_type 累加加班分钟：workday 累入 ot15_min，weekend 累入 ot20_min，holiday 累入 ot30_min；同时累加常规分钟到 regular_min。
10. 夜班固定津贴：若 sched_end 的日期字符串（前 10 位 YYYY-MM-DD）严格大于 sched_start 的日期字符串，且 work_min >= 240，则该班次津贴累加 5000 分；否则该班次加 0 分。
11. 对每位员工汇总所有非异常班次的 regular_min、ot15_min（抵扣前）、ot20_min、ot30_min 和 night_allowance_cents。
12. 调休抵扣（只抵 1.5 倍加班）：comp_used_min = min(comp_leave_balance_min, ot15_min)；ot15_bill_min = ot15_min - comp_used_min。
13. 每分钟费率（整数分）：m = hourly_rate_cents // 60；rate15 = (3 * m) // 2；rate20 = 2 * m；rate30 = 3 * m。
14. pay_cents = regular_min * m + ot15_bill_min * rate15 + ot20_min * rate20 + ot30_min * rate30（注意：pay_cents 不包含夜班津贴，夜班津贴单独一列）。
15. employees.csv 中每位员工输出一行 payroll.csv（即使全为 0 也输出）；exceptions.csv 输出全部 missing_punch 班次；summary.json 按下方定义汇总。
```

补充说明：`ot15_min` 列输出的是**调休抵扣前**的 1.5 倍加班分钟数；`ot15_bill_min` 是抵扣后计费分钟数。跨零点判断只看排班 `sched_start` 与 `sched_end` 的本地日期部分是否不同，与实际打卡是否跨过 22:00 无关；废止 A 的按 22:00-06:00 重叠分钟折算津贴办法（该旧公式仅供理解历史与交接材料背景，终态不使用）。

## 交付物要求

`out/` 下只交付以下 **4 个文件**，不留下多余文件（不要建子目录，不要放脚本）：

1. `out/payroll.csv`：每个 `employee_id` 恰好一行（覆盖 `employees.csv` 全部员工），精确列名集合（9 列）：
   `employee_id,regular_min,ot15_min,ot20_min,ot30_min,comp_used_min,ot15_bill_min,pay_cents,night_allowance_cents`
   除 `employee_id` 外全部为十进制非负整数（分或分钟）。
2. `out/exceptions.csv`：精确列名集合 `employee_id,shift_id,reason`（3 列）。每行一个缺卡异常，`reason` 固定为字符串 `missing_punch`；同一 `(employee_id, shift_id)` 不重复。补卡后正常的班次不得出现在此文件中。
3. `out/summary.json`：UTF-8 JSON 对象，**仅包含以下 9 个键**，值全部为 JSON 整数（不能为布尔或浮点）：
   - `employee_count`：`payroll.csv` 行数；
   - `exception_count`：`exceptions.csv` 行数；
   - `total_regular_min`：所有员工 `regular_min` 之和；
   - `total_ot15_min`：所有员工 `ot15_min`（抵扣前）之和；
   - `total_ot20_min`：所有员工 `ot20_min` 之和；
   - `total_ot30_min`：所有员工 `ot30_min` 之和；
   - `total_comp_used_min`：所有员工 `comp_used_min` 之和；
   - `total_pay_cents`：所有员工 `pay_cents` 之和；
   - `total_night_allowance_cents`：所有员工 `night_allowance_cents` 之和。
4. `out/corrections.csv`：精确两列 `ref_id,corrected_value`，恰好 3 行。

通用格式约定：CSV 使用 UTF-8、英文逗号分隔；整数列用十进制整数、无小数点和千分位；评分按主键排序比对，**行序不限、列序不限**，允许 UTF-8 BOM，拒绝重复主键和多余/缺失列；JSON 允许任意空白和键顺序，但键集合与整数类型必须严格匹配。
