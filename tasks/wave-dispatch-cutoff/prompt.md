# 仓库波次开通与冷链全局成本优化

你是仓储物流计划团队的排程优化工程师。12 月 12 日的发运方案经历多轮正式修订，前人半成品仍按旧的逐单贪心口径生成。请合并最终规则，同时决定**开通哪些班次、每单进入哪个已开通班次或留单**，使全局整数成本最小，并登记三处客观换算纠错。

## 输入文件与只读要求

`inputs/` 内所有文件（含子目录）必须保持原样，不得修改、移动、删除或新增：

- `orders.csv`：22 个订单，列为 `order_id,customer_id,address_id,temp_zone,priority,created_ts,carrier_route,is_frozen,pre_approved,penalty_cents`。`temp_zone` 为 `ambient/chilled/frozen`；`created_ts` 为 UTC ISO 字符串；两个管控标记只取字符串 `"true"/"false"`；`penalty_cents` 是该单留单罚金整数分。
- `shifts.csv`：6 个候选班次，列为 `shift_id,ship_ts,cap_ambient,cap_chilled,cap_frozen,open_cost_cents`。三个容量分别是该班该温层最多订单数；`open_cost_cents` 是开通该班的固定成本整数分，不开通就不发生。
- `order_costs.csv`：列为 `order_id,shift_id,handle_cost_cents`，完整给出每个订单分到每个班次时的处理成本整数分。不可行组合也有成本记录，但不得据此绕过可行性约束。
- `policy.md`：基线制度；`im-log.md`：含 `【正式修订 N-01/N-02/N-03】`、草案、未采纳提议和闲聊。
- `handoff/`：旧贪心草稿与笔记，存在冷链合并、B2 插队、冻结放行及 UTC 换算等错误，仅供参考，不可照搬。

## 效力、合并与客观纠错

只有以 `【正式修订 N-xx】` 开头并带发送时间、编号的通知有修订效力。按发送时间合并，后发正式通知只覆盖明确冲突条款，未提及条款继续有效；闲聊、口头提议和 `【修订草案】` 无效。N-02 的 B2 插队已被 N-03 撤销；N-02 的 `pre_approved` 放行与 N-03 的冷链独立约束继续有效。旧优先级、包裹组及逐单贪心仅作材料历史，不是本题优化目标或输出字段。

客观定律：1 分钟=60 秒，1 小时=3600 秒，30 分钟=1800 秒；北京时间（UTC+8）转 UTC 减 8 小时。三份正式通知各有且仅有一处括号换算注解错误，主文参数均正确。交付 `corrections.csv` 恰好三行，`corrected_value` 不带正号或前导零（UTC 时刻按指定格式）：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 主文锁单提前时长的正确秒数整数字符串 |
| `N-02` | 主文复核窗口的正确秒数整数字符串 |
| `N-03` | 主文北京时间对应的正确 UTC 时刻，严格 `YYYY-MM-DDTHH:MM:SSZ` |

即使参数仅作背景或已被覆盖，也必须登记其括号换算错误。

## 全部硬约束

1. 每个输入订单在 `waves.csv` 恰好一行，最多分到一个班次，也可留单（`shift_id=""`）。只能分到已开通班次。
2. 对每个开通班次和每个温层，分配订单数不得超过对应 `cap_*`；温层容量独立，不能串用。
3. 分配班次的 `ship_ts` 必须 **大于等于** 订单 `created_ts`。
4. 冷链顺延：若订单 `temp_zone=="chilled"` 且 `created_ts >= 2026-12-12T10:00:00Z`（主文北京时间 2026-12-12 18:00 的正确 UTC 换算），只能进入 `ship_ts >= 2026-12-12T12:00:00Z` 的班次；两个比较均含等号。其他订单不附加此下限。
5. 若 `is_frozen=="true"` 且 `pre_approved!="true"`，禁止分配，必须留单并照计罚金；`pre_approved=="true"` 的冻结标记订单可按其他规则正常分配。

## 目标函数与最优解判定

令 `O` 为开通班次集合，`A` 为成功分配集合，`U` 为留单集合，整数目标为：

```text
total_cost_cents = sum(open_cost_cents[s] for s in O)
                 + sum(handle_cost_cents[o,s] for (o,s) in A)
                 + sum(penalty_cents[o] for o in U)
```

**最小化总成本**。不得把优先级、发车早晚、分配单数或开通班次数作为额外目标。**任意满足全部硬约束且总成本等于全局最小值的方案均可接受，不要求唯一解。**

## 交付物与精确格式

`out/` 下只交付以下 **3 个文件**，不留下多余文件、子目录、脚本或缓存：

1. `waves.csv`：精确两列 `order_id,shift_id`。全部输入订单每单一行，`order_id` 不重复；留单的 `shift_id` 必须是空字符串，不能写 `None`、`null` 或 `unassigned`。
2. `manifest.json`：JSON 对象，仅含以下 5 个顶层键，整数必须是 JSON int（不能为 bool/float/string）：
   - `opened_shift_ids`：字符串数组，实际开通班次，按 `shift_id` 字典序升序且不重复；
   - `total_cost_cents`：非负整数，等于由 `waves.csv` 和开通集合重算的总成本；
   - `assigned_count`、`unassigned_count`：非负整数，分别等于非空/空 `shift_id` 行数；
   - `shift_usage`：数组，覆盖全部 6 个输入班次各一次（未开通班也列出）。每个元素仅含 `shift_id,used_ambient,used_chilled,used_frozen` 四键，用量为非负整数，与 `waves.csv` 一致。数组顺序不限。
3. `corrections.csv`：精确两列 `ref_id,corrected_value`，恰好三行，`ref_id` 集合为 `N-01/N-02/N-03`。

CSV 使用 UTF-8 逗号格式；评分接受行序、列序、UTF-8 BOM 差异，拒绝重复主键、缺列、多列和行列宽不符。JSON 接受任意空白和键顺序，拒绝重复键及类型混同。
