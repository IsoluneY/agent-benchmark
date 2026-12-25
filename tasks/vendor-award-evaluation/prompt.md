# 多标段供应商组合授标全局优化

你是采购评标系统工程师。`java`、`frontend`、`qa`、`ops` 四标段的评标办法经历 A、B、C 三轮部分覆盖修订。除精确折算报价、资格和综合分外，还需在**每家供应商全局最多两个正份额标段**的耦合约束下，联合决定各标段授标组合，使全局整数价值最大。旧 `handoff/` 半成品与逐标段贪心均不能直接照搬。

## 输入与修订效力

`inputs/` 全部文件（含 `handoff/`）必须逐字节保持原样：

- `suppliers.csv`：`supplier_id,related_group_id,blacklisted,cert_expiry_date,perf_cp,tech_cp`；分数为厘分整数，同关联组表示关联。
- `bids.csv`：`track,supplier_id,price_incl_tax_cents,tax_pct`，每个 `(track,supplier_id)` 唯一，含税价为整数分，税率为百分数整数。
- `limits.csv`：`track,max_price_excl_tax_cents`，各标段不含税最高限价。
- `policy.md`、`im-log.md`：A 旧制度及正式通知 N-01/N-02/N-03、未采纳提议和闲聊。
- `handoff/`：按含税价、旧权重和旧资格口径生成的半成品，另有最低价范围与舍入错误，仅供参考。

只有带 `【正式修订 N-xx】` 标记且有发送时间、编号的通知有修订效力。按时间先后合并，后发通知只覆盖明确冲突条款；N-01 不含税口径继续有效，N-02 权重已被 N-03 的 50/35/15 覆盖，但关联回避与分差份额规则保留，N-03 履约门槛降为 60 分。

## 客观纠错

客观定律：`1%=100 bp`，`1 分=100 厘分`。三份正式通知各有且仅有一处括号换算注解错误，主文参数正确。`out/corrections.csv` 固定两列 `ref_id,corrected_value`，恰好三行，值为无正号、无前导零的十进制非负整数字符串：

| ref_id | 格式说明 |
| --- | --- |
| `N-01` | 主文税率 6% 对应的正确基点整数 |
| `N-02` | 主文 8.00 分分差对应的正确厘分整数 |
| `N-03` | 主文履约权重百分数对应的正确基点整数 |

## 评分与资格终态规则

固定 `bid_date="2026-11-20"`。使用 `Decimal`（精度 50），只在指定位置以 `ROUND_HALF_UP` 舍入到整数一次。

每行均计算不含税价，包括被否决行：

```python
tax_bp = int(tax_pct) * 100
price_excl_tax_cents = int((Decimal(price_incl_tax_cents) * 10000 / (10000 + tax_bp)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
```

按顺序命中首项即否决：① `blacklisted=="true"` → `blacklisted`；② `cert_expiry_date < bid_date` → `cert_expired`（等于开标日有效）；③ 不含税价 **严格大于** 限价 → `over_limit`（等于限价合格）；④ `perf_cp < 6000` → `low_perf`（等于 6000 合格）。否决行 `qualified="false"`、`total_score_cp=0`，原因填对应码；合格行原因为空字符串。

每标段先在合格行中取最低不含税价 `min_excl_tax`，再仅对合格行计算：

```python
price_part = Decimal(min_excl_tax) * 5000 / Decimal(price_excl_tax_cents)
other_part = (Decimal(perf_cp) * 35 + Decimal(tech_cp) * 15) / 100
total_score_cp = int((price_part + other_part).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
```

被否决的低价不得进入 `min_excl_tax`。

## 全局组合授标规则

每标段合格供应商按 `(total_score_cp 降序, supplier_id 升序)` 形成候选序。全局优化可因产能跳过候选，但每个标段实际选择必须满足：

1. **单家方案**：选任一合格供应商，`share_pct=100,rank=1`。
2. **两家方案**：选两家不同 `related_group_id` 的合格供应商；排名较高者为 `c1`，另一家为 `c2`。仅当 `diff_cp=c1.score-c2.score < 800` 时，两家分别输出 `(share_pct=70,rank=1)`、`(share_pct=30,rank=2)`。若所选前两家 `diff_cp>=800`，只让 `c1` 以 100% 获正份额，等价于单家方案；`c2` 不写 0 份额行。
3. 关联互斥只约束同一标段两个正份额中标人；不同标段不受关联组限制。允许为了全局价值不取本标段排名最高者。
4. **全局产能**：每家供应商在全部标段中最多出现于 **2 个** `share_pct>0` 的中标行；100% 中标也计一个标段。
5. 无合格供应商的标段流标，无中标行、价值 0。不允许主动流标：有合格供应商且仍有人未达到产能上限时必须授标；只有所有合格供应商均已被其他标段占满 2 个正份额时才可被动流标。公开数据保证最优解中所有有合格供应商的标段均能授标。

单家方案标段价值为 `score*100`；70/30 方案价值为 `c1.score*70+c2.score*30`；流标为 0。全局目标 `objective_value_cp` 为四标段价值之和，**最大化，保持整数，不再除以 100**。任意达到全局最大值的合法授标组合均接受，不要求唯一解。

## 交付物精确格式

`out/` 下只交付以下 **4 个文件**，无多余文件、子目录、脚本或缓存：

1. `scores.csv`：精确六列 `track,supplier_id,price_excl_tax_cents,qualified,disqualify_reason,total_score_cp`，恰好覆盖全部投标组合。
2. `award.csv`：精确四列 `track,supplier_id,share_pct,rank`，主键 `(track,supplier_id)`，仅列正份额中标行。
3. `summary.json`：仅含 6 键，整数均为严格 JSON int：
   - `track_count`：标段总数；
   - `awarded_track_count`：有中标行标段数；
   - `failed_tracks`：无中标行标段字符串数组，字典序升序；
   - `total_awardee_rows`：`award.csv` 行数；
   - `objective_value_cp`：全局目标整数；
   - `per_track_value_cp`：对象，恰好以全部标段名为键，值为对应整数价值（流标为 0）。
4. `corrections.csv`：格式见上文。

CSV 接受行序、列序与 UTF-8 BOM 差异，按主键识别且拒绝重复；整数列匹配 `^\d+$`，允许前导零，拒绝小数、千分位和布尔字样。JSON 接受空白与键顺序差异，拒绝重复键、布尔/浮点冒充整数。
