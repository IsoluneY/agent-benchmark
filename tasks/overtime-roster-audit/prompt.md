# 工时核算与最小成本补班全局优化

你是人力资源薪酬组的核算与排班优化工程师。请先按最终修订制度核算既有排班的工时、加班费和夜班津贴，再为全部新增缺口联合选择补班员工。补班受技能、可用性、周工时与 11 小时休息间隔共同约束，必须达到全局最小整数成本，不能逐缺口贪心。

## 输入文件与只读要求

`inputs/` 内全部文件（含 `handoff/`）必须保持原样：

- `employees.csv`：`employee_id,dept,hourly_rate_cents,comp_leave_balance_min`；时薪为整数分且是 120 的倍数，调休余额为分钟。
- `shifts.csv`：`shift_id,employee_id,sched_start,sched_end,day_type,planned_min`。本地时间格式为 `YYYY-MM-DD HH:MM`，跨日结束日期已明确；`planned_min=sched_end-sched_start` 的整数分钟。`day_type` 为 `workday/weekend/holiday`。
- `punches.csv`：`employee_id,shift_id,in_ts,out_ts`，空字符串表示缺卡，同班次至多一行，也可能无行。
- `supplements.csv`：已审批补卡 `request_id,employee_id,shift_id,approved_in,approved_out`，同班次多张时取 `request_id` 字典序最小者。
- `gaps.csv`：6 个缺口，列为 `gap_id,need_skill,start,end,gap_minutes`；时间格式同排班，`gap_minutes=end-start`。
- `candidates.csv`：`employee_id,skills,hourly_rate_cents,weekly_cap_min`；`skills` 用分号分隔，时薪为 120 的倍数，周上限为分钟。
- `availability.csv`：`employee_id,avail_start,avail_end`，同一员工可有多条闭区间可用时间。
- `policy.md`、`im-log.md`：基线制度、A/B/C 正式部分覆盖通知及无效草案、闲聊。
- `handoff/`：旧薪酬草稿，仍混用 30 分钟豁免、无提前封顶、旧夜班折算和错误调休口径，仅供参考。

## 修订与事实纠错

只有 `【正式修订 N-xx】` 有修订效力，按时间部分覆盖；N-03 最终规定 10 分钟迟到豁免、30 分钟提前打卡上限、调休只抵 1.5 倍加班、跨零点固定夜班津贴。客观定律为 1 分钟=60 秒、15 分钟=900 秒、30 分钟=1800 秒。三份正式通知各有一处括号秒数注解错误，主文参数正确。`corrections.csv` 恰好三行，`corrected_value` 为无正号、无前导零的十进制非负整数字符串：N-01/N-02 填各自主文迟到豁免对应的正确秒数，N-03 填提前打卡上限对应的正确秒数。被覆盖通知的错误仍须登记。

## 既有排班薪酬规则

补卡优先于打卡。若生效上班或下班时间为空，记录 `(employee_id,shift_id,"missing_punch")`，该班次常规、加班和夜班津贴均为 0。其他班次按整分钟计算：

1. 若 `in_t>=sched_start`，迟到不超过 10 分钟（含 10）则 `start_eff=sched_start`，否则 `start_eff=in_t`。
2. 若提前打卡，`start_eff=max(in_t,sched_start-1800 秒)`。
3. `end_eff=out_t`，`work_min=max(0,end_eff-start_eff)`；常规分钟为 `min(work_min,planned_min)`，加班分钟为 `max(0,work_min-planned_min)`。
4. `workday/weekend/holiday` 加班分别累入 `ot15_min/ot20_min/ot30_min`。`ot15_min` 输出抵扣前数值。
5. 仅当排班结束日期严格大于开始日期且 `work_min>=240`（含 240），该班夜班固定津贴为 5000 分，否则 0；不再使用 A 的 22:00-06:00 重叠分钟折算。
6. `comp_used_min=min(comp_leave_balance_min,ot15_min)`，`ot15_bill_min=ot15_min-comp_used_min`；调休不抵 2 倍或 3 倍加班。
7. 令 `m=hourly_rate_cents//60`，则 `pay_cents=regular_min*m+ot15_bill_min*(3*m//2)+ot20_min*(2*m)+ot30_min*(3*m)`。夜班津贴不计入 `pay_cents`。

## 补班全部硬约束与目标

每个缺口必须选择**恰好一名**候选员工，全部缺口均须覆盖；每员工每缺口最多一次。一个合法全局方案同时满足：

1. 技能：`need_skill` 必须出现在该员工以分号拆分的 `skills` 中。
2. 可用性：缺口完整闭区间 `[start,end]` 必须落在该员工某一条 `[avail_start,avail_end]` 内，端点相等允许。
3. 周工时：该员工全部既有排班 `planned_min` 之和（无论是否缺卡）加上其全部补班 `gap_minutes` 之和，必须 `<=weekly_cap_min`。
4. 休息间隔：合并该员工既有排班与补班，按开始时间排序，任意相邻两班满足 `后一班.start-前一班.end>=660 分钟`。既有排班之间已保证合法；补班之间及补班与既有排班之间也检查。这里使用排班时间，不使用打卡时间。
5. 成本：`cost_cents=gap_minutes*(candidates.hourly_rate_cents//60)`；总成本为各缺口成本之和，使用补班候选表时薪，不混入薪酬 `pay_cents`。

**最小化 `backfill_total_cost_cents`。任意满足全部约束且总成本等于全局最小值的方案均接受，不要求唯一解。** 数据保证存在全覆盖可行解。

## 交付物精确格式

`out/` 下只交付以下 **5 个文件**，无多余文件、子目录、脚本或缓存：

1. `payroll.csv`：每位 `employees.csv` 员工一行，精确九列 `employee_id,regular_min,ot15_min,ot20_min,ot30_min,comp_used_min,ot15_bill_min,pay_cents,night_allowance_cents`。
2. `exceptions.csv`：精确三列 `employee_id,shift_id,reason`，仅含全部缺卡异常，`reason` 固定 `missing_punch`。
3. `backfill_plan.csv`：精确三列 `gap_id,employee_id,cost_cents`，每缺口恰好一行，`cost_cents` 必须按上式重算一致。
4. `summary.json`：仅含 11 键，全部为严格 JSON int：
   `employee_count,exception_count,total_regular_min,total_ot15_min,total_ot20_min,total_ot30_min,total_comp_used_min,total_pay_cents,total_night_allowance_cents,backfill_total_cost_cents,backfill_gap_count`。
   前九项沿用薪酬汇总口径；`backfill_total_cost_cents` 等于补班计划成本合计，`backfill_gap_count` 等于计划行数。补班成本不得混入 `total_pay_cents` 或夜班津贴。
5. `corrections.csv`：精确两列 `ref_id,corrected_value`，恰好三行。

CSV 接受行序、列序与 UTF-8 BOM 差异，拒绝重复主键、列集合错误或行列宽不符；非负整数列使用十进制整数字符串，不接受小数、千分位或布尔字样。JSON 接受空白和键顺序差异，拒绝重复键与 bool/float/string 冒充整数。
