# 多标段供应商评标与份额分配

## 一、工作场景与目标

你是采购评标系统工程师。四个技术方向（`java`、`frontend`、`qa`、`ops`）框架招标开标在即，评标办法经历了 A、B、C 三轮部分覆盖修订，群聊里还有大量未采纳提议与闲聊，`handoff/` 里留着前人按旧口径做的半成品。请合并出**最终生效**的评标规则，精确计算每行投标的不含税报价、资格结论与综合分，完成关联回避与份额分配，交付规定的 4 个文件。

## 二、可用资料（`inputs/` 保持原样，严禁修改）

- `inputs/policy.md`：A 旧版评标办法（含税价口径、权重 50/30/20、履约门槛 70 分、仅第一名 100% 份额、无关联回避）。
- `inputs/im-log.md`：群聊记录，含正式修订通知 `【正式修订 N-01】`、`【正式修订 N-02】`、`【正式修订 N-03】` 及闲聊、口头提议、草稿批注。
- `inputs/bids.csv`：报价明细，列 `track,supplier_id,price_incl_tax_cents,tax_pct`。`price_incl_tax_cents` 为含税报价整数分；`tax_pct` 为百分数税率整数字符串（如 `"6"` 表示 6%，`"13"` 表示 13%）。每个 `(track, supplier_id)` 组合唯一。
- `inputs/suppliers.csv`：供应商主数据，每个 `supplier_id` 一行，列 `supplier_id,related_group_id,blacklisted,cert_expiry_date,perf_cp,tech_cp`：
  - `related_group_id`：非空字符串关联组标识，不同组表示无关联，同组表示存在关联关系；
  - `blacklisted`：字符串 `"true"` 或 `"false"`；
  - `cert_expiry_date`：`YYYY-MM-DD` 日期字符串；
  - `perf_cp`：履约百分制分数的厘分整数（如 `8550` 表示 85.50 分）；
  - `tech_cp`：技术百分制分数的厘分整数。
- `inputs/limits.csv`：各方向不含税最高限价，列 `track,max_price_excl_tax_cents`（整数分）。
- `inputs/handoff/`：前人留下的半成品评分 CSV 与说明，按 A 旧口径（含税价、70 分门槛、100% 份额等）并混入错误生成，**仅供参考，不可照搬**。

**输入保护要求**：不得修改、删除或新增 `inputs/` 内任何文件，评分器会逐字节比对 `inputs/`。

## 三、效力与合并元规则

1. 只有以 `【正式修订 N-xx】` 开头的消息才具有正式修订效力（编号如 N-01、N-02、N-03）。
2. 按发送时间先后合并；后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款继续有效。
3. 群聊闲聊、口头提议、草稿批注、个人转述均不改变规则。被覆盖的旧权重、旧门槛、旧含税口径不再生效。

## 四、客观常量与事实纠错规则

客观换算定律：
- 税率百分数与基点：`1% = 100 bp`。`tax_pct` 为百分数整数（如 `6` 表示 6%），换算基点为 `tax_bp = int(tax_pct) * 100`。
- 分数与厘分：`1 分 = 100 厘分`。

正式通知 `N-01`、`N-02`、`N-03` 中**各有且仅有 1 处**括号内换算注解与上述客观定律冲突，**通知主文参数均正确**。请找出并纠正，主计算必须使用纠正后的正确换算值（见第五节公式中的参数定义），并在 `out/corrections.csv` 中登记。

## 五、终态业务规则

固定开标日期：`bid_date = "2026-11-20"`。所有小数运算统一使用 Python `decimal.Decimal`，精度设为 `getcontext().prec = 50`，舍入统一用 `quantize(Decimal("1"), rounding=ROUND_HALF_UP)`（十进制四舍五入到整数，**只在指定位置舍入一次**）。

### 1. 不含税报价换算（所有投标行都要算）

对每一行投标，无论最终是否被否决，都计算：
```python
tax_bp = int(tax_pct) * 100
price_excl_tax_cents = int(
    (Decimal(int(price_incl_tax_cents)) * Decimal(10000) / Decimal(10000 + tax_bp))
    .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
)
```
例：`price_incl_tax_cents = 106006`、`tax_pct = "6"` 时，未舍入值为 `1060060000 / 10600 = 100005.660377...`，舍入后 `price_excl_tax_cents = 100006`。

### 2. 资格否决与优先级（按行独立判定）

对每行 `(track, supplier_id)` 按以下顺序依次检查，命中第一项即被否决，`disqualify_reason` 取对应枚举：
1. `blacklisted == "true"` → `"blacklisted"`；
2. `cert_expiry_date < bid_date`（字符串日期比较，**等于 `"2026-11-20"` 有效**）→ `"cert_expired"`；
3. `price_excl_tax_cents > max_price_excl_tax_cents`（严格 `>`，**正好等于限价合格**）→ `"over_limit"`；
4. `perf_cp < 6000`（C 将履约门槛从 A 的 70 分降为 60 分 = 6000 厘分，**正好 6000 合格**）→ `"low_perf"`。

输出取值：
- 被否决行：`qualified` 填字符串 `"false"`，`disqualify_reason` 填上述原因码，`total_score_cp` 填整数 `0`；`price_excl_tax_cents` **仍填按第 1 步真实算出的不含税报价整数**（不要填 0）。
- 合格行：`qualified` 填字符串 `"true"`，`disqualify_reason` 填空字符串 `""`，`total_score_cp` 按第 3 步计算。

### 3. 综合分计算（仅合格投标参与）

终态权重为**价格 50%、履约 35%、技术 15%**（N-03 主文）。对每个方向 `track`，先取该方向**所有合格投标**中的最小不含税报价 `min_excl_tax`（注意：只在合格投标中取最小值，被否决的低价投标不参与），再对该方向每个合格投标计算：

```python
price_part = Decimal(min_excl_tax) * Decimal(5000) / Decimal(price_excl_tax_cents)
other_part = (Decimal(perf_cp) * Decimal(35) + Decimal(tech_cp) * Decimal(15)) / Decimal(100)
total_score_cp = int((price_part + other_part).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
```
说明：`min_excl_tax * 100 / price_excl_tax_cents` 是该投标的价格百分制得分（满分 100），乘价格权重 `0.50` 再乘 `100` 转为厘分即 `min_excl_tax * 5000 / price_excl_tax_cents`；`perf_cp * 35 / 100` 与 `tech_cp * 15 / 100` 分别是履约（35%）与技术（15%）权重贡献的厘分值。**中间过程不得提前舍入，只在相加后舍入一次**，结果为非负整数厘分。被否决行的 `total_score_cp` 一律为 `0`。

数值例子：某方向合格投标的最小不含税报价 `min_excl_tax = 1000000`，某合格供应商 `price_excl_tax_cents = 1100000`、`perf_cp = 9000`、`tech_cp = 8000`，则 `price_part = 4545.454545...`、`other_part = 4350`，相加为 `8895.454545...`，舍入后 `total_score_cp = 8895`。

### 4. 排序、关联回避与份额分配

某方向合格投标按 `(total_score_cp 降序, supplier_id 字典序升序)` 排序（`total_score_cp` 为已舍入整数），得到初始序列 `ranked`。份额规则伪代码如下：

```text
1. 若该方向合格投标为空：该方向流标，award.csv 中无该方向行。
2. 否则 c1 = ranked[0]（初始第 1 名）。
3. 构造 rest：从 ranked[1:] 中剔除所有与 c1 的 related_group_id 相同的候选，保持剩余顺序。
4. 若 rest 非空则 c2 = rest[0]，否则 c2 = None（不存在第二名候选）。
5. 若 c2 为 None：仅 c1 中标，share_pct = 100，rank = 1。
6. 若 c2 存在：计算整数分差 diff_cp = c1.total_score_cp - c2.total_score_cp（舍入后整数之差）。
7. diff_limit_cp 定义为 N-02 主文“分差达到 8.00 分”按 1 分 = 100 厘分换算的正确厘分整数（不要采用 N-02 错误括号里的厘分数值）。
8. 若 diff_cp >= diff_limit_cp（注意是大于等于，含恰好等于阈值）：仅 c1 中标，share_pct = 100，rank = 1。
9. 否则：c1 中标 share_pct = 70、rank = 1；c2 中标 share_pct = 30、rank = 2。
```
`award.csv` 只列份额大于 0 的中标人，每方向 `share_pct` 总和恒为 `100`（有中标人时）。

### 5. 事实纠错交付 `out/corrections.csv`

固定两列 `ref_id,corrected_value`（列顺序不限），**恰好 3 行**，行序不限。正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，**不要添加其他行**。
每行 `ref_id` 填通知编号，`corrected_value` 必须是**无正号、无前导零的十进制非负整数字符串**（例如 `"1200"` 合法，`"01200"`、`"+1200"` 均不合法）：

| ref_id | `corrected_value` 格式说明 |
| --- | --- |
| `N-01` | 税率 `6`（即 6%）按客观定律折算后的正确基点 `tax_bp` 整数字符串 |
| `N-02` | 主文 8.00 分分差阈值换算后的正确厘分整数值字符串 |
| `N-03` | 主文履约权重百分数按 `1% = 100 bp` 换算后的正确基点整数字符串 |

## 六、交付物清单与精确格式

`out/` 下**只交付以下 4 个文件，不留下任何多余文件**（无子目录、脚本或缓存文件）。所有文件 UTF-8 编码（不带 BOM 亦可读，但建议标准 UTF-8），CSV 用标准逗号分隔、含表头。CSV 行顺序不影响评分（按主键排序比对），列顺序不影响评分（按列名读取），但不得有重复主键或多余/缺失列。整数列用十进制非负整数字符串（`^\d+$`），不写小数点、千分位、布尔字样或正负号。

### 1. `out/scores.csv`
- 表头：`track,supplier_id,price_excl_tax_cents,qualified,disqualify_reason,total_score_cp`
- 主键：`(track, supplier_id)`。必须恰好覆盖 `bids.csv` 中出现的全部 `(track, supplier_id)` 组合（行数与 bids 一致）。
- `price_excl_tax_cents`：非负整数字符串（所有行都填真实计算的不含税价）。
- `qualified`：字符串 `"true"` 或 `"false"`（小写）。
- `disqualify_reason`：被否决原因码，合格行填空字符串 `""`。
- `total_score_cp`：非负整数字符串，被否决行为 `"0"`。

### 2. `out/award.csv`
- 表头：`track,supplier_id,share_pct,rank`
- 主键：`(track, supplier_id)`。只含份额 > 0 的中标人；流标方向不出现任何行。

### 3. `out/summary.json`
JSON 对象，**精确键集合且仅含以下 5 个键**（注意 JSON 整数不能写成布尔或浮点）：
- `track_count`：整数，恒为 `4`；
- `awarded_track_count`：整数，有中标人的方向数；
- `failed_tracks`：字符串数组，无中标人的方向名列表，按字典序**升序**排列（全部方向都有中标人时为 `[]`）；
- `total_awardee_rows`：整数，等于 `award.csv` 的数据行数；
- `sum_first_rank_score_cp`：整数，各方向 `rank` 为 `1` 的中标人在 `scores.csv` 中对应的 `total_score_cp` 之和（流标方向贡献 0）。

### 4. `out/corrections.csv`
见第五节第 5 小节。

## 七、评分器说明

评分器只读候选 `out/` 与可信期望/原输入，不执行候选脚本。包含 8 个独立检查项：输入保持原样、交付 schema、不含税价与资格结论、综合分公式、中标集合与关联回避及名次、份额比例分配、事实纠错、汇总一致性。格式损坏、缺文件或类型错误会被捕获并判对应项失败。
