# 仓库波次拣货与冷链截单排程

你是仓储物流计划团队的排程审计工程师。12 月 12 日的仓库发运波次方案经历了多轮正式通知调整，前人留下的排程半成品口径混乱。请按最终生效规则生成波次分配、未分配清单、班次容量舱单和客观事实纠错表。

## 输入文件与只读要求

`inputs/` 目录内的所有文件（含子目录）**必须保持原样，不得修改、移动或删除**：

- `inputs/orders.csv`：订单明细，约 1000 行，列为 `order_id,customer_id,address_id,temp_zone,priority,created_ts,carrier_route,is_frozen,pre_approved`。
  - `temp_zone`：`ambient`（常温）、`chilled`（冷藏）、`frozen`（冷冻）。
  - `priority`：`normal`、`urgent`、`medical`。
  - `created_ts`：UTC ISO 字符串（如 `2026-12-12T09:59:59Z`），可解析为 UTC epoch 秒比较。
  - `carrier_route`：承运线路（如 `B1`、`B2`、`C1`）。
  - `is_frozen`：`"true"` 或 `"false"`（业务管控冻结标记，与 `temp_zone` 是**相互独立**的字段）；`pre_approved`：`"true"` 或 `"false"`。
- `inputs/shifts.csv`：班次表，列为 `shift_id,ship_ts,cap_ambient,cap_chilled,cap_frozen`。`ship_ts` 为 UTC ISO 字符串；三个 `cap_*` 为对应温层的整数容量（单位为订单数）。
- `inputs/policy.md`：基础排程制度（早期基线规则）。
- `inputs/im-log.md`：IM 群聊记录（含正式修订通知、闲聊、草案与未采纳提议）。
- `inputs/handoff/`：前人留下的半成品草稿与笔记（按过时的 A 或 A+B 混合口径生成，另有基础错误）。仅供参考，不可照搬，也不要修改它。

## 效力与合并元规则

1. 正式修订通知必须**以 `【正式修订】` 开头（本题形如 `【正式修订 N-01】`、`【正式修订 N-02】`、`【正式修订 N-03】`）**，并带发送时间与通知编号。只有带该标记的通知有修订效力。
2. 按发送时间先后合并：后发正式通知**只覆盖与其明确冲突的条款**，未提及的先前条款继续有效。
3. 群聊闲聊、口头提议、未标正式的个人建议、`【修订草案】` 等草稿批注均不改变规则。
4. 业务规则冲突时以合并后的最终规则为准；单位与时间换算遵循客观定律。

## 客观定律常量与事实纠错规则

本题适用的客观换算定律：1 分钟 = 60 秒；1 小时 = 60 分钟 = 3600 秒；30 分钟 = 1800 秒；北京时间（UTC+8）比 UTC 快 8 小时，北京时间转 UTC 需减去 8 小时（28800 秒）。业务阈值本身属于业务约定，不得改动。

正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（各通知的主文参数均正确），请找出并纠正，不要添加其他行。交付 `out/corrections.csv`，固定两列 `ref_id,corrected_value`，恰好 3 行（行序不限）。每行 `ref_id` 填通知编号，`corrected_value` 按下表规定格式填写（只给单位/格式，不给数值答案；若要求整数，必须是无正号、无前导零的十进制非负整数字符串）：

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 该通知主文波次锁单提前时长换算成秒后的正确秒数整数字符串 |
| `N-02` | 该通知主文复核窗口分钟数换算成秒后的正确秒数整数字符串 |
| `N-03` | 该通知主文北京时间换算成的正确 UTC 时刻字符串，格式严格为 `YYYY-MM-DDTHH:MM:SSZ`（以 `Z` 结尾，无空格、无小数秒） |

注意：即使某项业务参数只作背景说明或后来被覆盖，只要通知中括号换算注解客观错误，就必须登记。

## 最终业务规则

### 1. 参与分配资格（冻结与放行）

对每个订单：若 `is_frozen == "true"` 且 `pre_approved != "true"`，该订单直接放入 `unassigned.csv`，`reason = "frozen"`，不参与后续排序、不占用任何班次容量。其余订单（包括 `is_frozen == "true"` 但 `pre_approved == "true"` 的已放行订单）全部参与分配。（`N-01` 的锁单提前小时数、`N-02` 的复核窗口分钟数仅作制度背景与纠错考点，不额外过滤订单。）

### 2. 包裹组标签 `package_group`

包裹组只是输出标签，**不作为班次绑定约束，也不放大容量占用**。终态规则（`C` 修订后）：

- 若 `temp_zone == "ambient"`：`package_group = "PG-" + customer_id + "-" + address_id`（仅常温按客户+地址合并）。
- 若 `temp_zone == "chilled"` 或 `temp_zone == "frozen"`：`package_group = "PG-" + order_id`（冷链每单独立包裹组，**不按客户合并**）。

### 3. 排序优先级

参与分配的订单按以下键**升序**排列：

`(-priority_rank, created_epoch, order_id)`

其中 `priority_rank` 映射为：`medical = 3`、`urgent = 2`、`normal = 1`；`created_epoch` 为 `created_ts` 解析出的 UTC epoch 秒；`order_id` 按字符串字典序升序。**排序键不包含 `carrier_route`**（B2 线路插队已被最终通知撤销）。

### 4. 逐单贪心分配与冷藏顺延

班次候选列表按 `(ship_epoch, shift_id)` 升序排列。每个订单只占用对应温层 **1 个名额**（`remaining >= 1` 即可，不按包裹组放大）。

- **冷藏顺延约束**：若订单 `temp_zone == "chilled"` 且其 `created_ts` 解析后的 UTC 时刻 **大于等于** 北京时间 `2026-12-12 18:00:00` 所对应的 UTC 时刻（用北京时间减 8 小时正确换算，勿用括号错误注解），则该订单只能进入 `ship_ts` 大于等于 北京时间 `2026-12-12 20:00:00` 所对应的 UTC 时刻 的班次；其余订单（含冷藏但创建时刻早于该门槛的订单）不受此班次下限限制。

确定性伪代码（10 行）：

```text
1. shifts 按 (ship_epoch, shift_id) 升序排列；每个班次初始化 remaining[zone] = cap[zone]（zone 为 ambient/chilled/frozen）。
2. 对每个 is_frozen=="true" 且 pre_approved!="true" 的订单记 unassigned="frozen"，从待分配列表剔除。
3. 其余每个订单按规则计算 package_group 标签（仅打标，不合并容量或绑定班次）。
4. 将待分配订单按 (-priority_rank, created_epoch, order_id) 升序排列。
5. 依次取出下一个待分配订单 o，置 chosen = None。
6. 按顺序遍历班次 s：若 remaining[s][o.temp_zone] < 1，跳过 s。
7. 若 o.temp_zone=="chilled" 且 o.created_epoch >= UTC(北京 2026-12-12 18:00:00) 且 s.ship_epoch < UTC(北京 2026-12-12 20:00:00)，跳过 s。
8. 若 s 未被跳过：令 chosen = s，remaining[s][o.temp_zone] 减 1，记录 (o.order_id, o.package_group, s.shift_id)，结束对 o 的遍历。
9. 若遍历完所有班次 chosen 仍为 None：记录 unassigned(o.order_id, "no_capacity")。
10. 全部订单处理完后，按班次统计 used_*（原容量减 remaining）与 remaining_*，计算总数并写入 manifest.json。
```

## 交付物要求

`out/` 下只交付以下 **4 个文件**，不留下多余文件（不要建子目录，不要放脚本）：

1. `out/waves.csv`：仅包含成功分配的订单，每单一行，精确列名集合 `order_id,package_group,shift_id`（3 列）。`order_id` 不重复。
2. `out/unassigned.csv`：仅包含未分配订单，每单一行，精确列名集合 `order_id,reason`（2 列），`reason` 只能是 `"frozen"` 或 `"no_capacity"`。`order_id` 不重复，且与 `waves.csv` 不重叠、二者并集恰好等于 `orders.csv` 全部 `order_id`。
3. `out/manifest.json`：UTF-8 JSON 对象，**仅包含以下 4 个顶层键**，值类型严格匹配（整数不能写成布尔或浮点）：
   - `shift_usage`：列表，覆盖 `shifts.csv` 中每个班次恰好一次。每个元素**仅包含** 7 个键：`shift_id`（字符串）以及 `used_ambient`、`used_chilled`、`used_frozen`、`remaining_ambient`、`remaining_chilled`、`remaining_frozen`（均为非负整数）。建议按 `shift_id` 升序排列。
   - `assigned_count`：整数，成功分配订单数（等于 `waves.csv` 行数）。
   - `unassigned_count`：整数，未分配订单数（等于 `unassigned.csv` 行数）。
   - `unassigned_by_reason`：仅含两个键 `"frozen"` 和 `"no_capacity"` 的对象，值为对应原因的非负整数计数。
4. `out/corrections.csv`：精确两列 `ref_id,corrected_value`，恰好 3 行。

通用格式约定：CSV 使用 UTF-8、英文逗号分隔；整数列用十进制整数、无小数点和千分位；评分按主键 `order_id` 排序比对，**行序不限、列序不限**，允许 UTF-8 BOM，拒绝重复主键和多余/缺失列；JSON 允许任意空白和键顺序（`shift_usage` 列表顺序也不影响评分，但元素内键集合与整数类型必须严格一致）。
