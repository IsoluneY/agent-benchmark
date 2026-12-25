# 框招供应商评标办法（A 旧版，v1.0）

发布日期：2026-11-10
起草人：A（采购评审负责人）

## 1. 开标与基本数据

- 固定开标日期：`bid_date = "2026-11-20"`。
- 标段（技术方向）固定 4 个：`java`、`frontend`、`qa`、`ops`。
- 供应商主数据 `suppliers.csv` 字段：`supplier_id`、`related_group_id`（非空关联组标识，无关联供应商各自独占一个组）、`blacklisted`（`"true"`/`"false"`）、`cert_expiry_date`（`YYYY-MM-DD`）、`perf_cp`（履约分厘分整数，如 8550 表示 85.50 分）、`tech_cp`（技术分厘分整数）。
- 报价明细 `bids.csv`：`track,supplier_id,price_incl_tax_cents,tax_pct`，其中 `price_incl_tax_cents` 为含税报价整数分，`tax_pct` 为百分数税率整数字符串。每个 `(track, supplier_id)` 最多出现一次。
- 限价表 `limits.csv`：`track,max_price_excl_tax_cents`。A 旧版暂按含税价近似比较，后续正式修订已调整。

## 2. A 旧版资格否决顺序

对每行投标依次检查，命中第一项即否决：
1. `blacklisted == "true"`：原因码 `blacklisted`；
2. `cert_expiry_date < bid_date`：原因码 `cert_expired`（等于开标日有效）；
3. 报价超过该方向最高限价：原因码 `over_limit`；
4. `perf_cp < 7000`（A 原履约门槛 70 分，即 7000 厘分）：原因码 `low_perf`。

全部被否决行 `qualified` 为 `false`、`total_score_cp` 填 `0`；合格行 `qualified` 为 `true`、`disqualify_reason` 为空字符串。

## 3. A 旧版综合分与中标份额

- A 旧版价格分按**含税报价**计算，权重为价格 50%、履约 30%、技术 20%。
- 合格投标按 `total_score_cp` 降序、`supplier_id` 字典序升序排列。
- A 旧版**不做关联回避**，每个方向只取综合分第 1 名中标，`share_pct = 100`、`rank = 1`；若某方向无合格投标则该方向流标，无中标行。
