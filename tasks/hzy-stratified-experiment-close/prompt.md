# 集群随机实验的可复算管线结案

## 工作场景与目标

灰度由租户随机分组，用户别名可被重新登记，最终想衡量租户平均提升。交接包应区分污染、洗脱期与观察未满，以及退款后的净转化。

## 可用资料

- `inputs/accounts.json`：账号的 tenant 和 stratum。
- `inputs/identity.json`：`[alias,account,active_from,active_until,recorded]`。
- `inputs/assignments.json`：`[tenant,active_from,active_until,recorded,arm]`。
- `inputs/exposures.json`：`[exposure_id,alias,tick,arm]`。
- `inputs/orders.json`：`[order_id,alias,placed_tick,seen_tick,revision,net_cents]`，负值记当期退款或冲回。
- `inputs/experiment.json`：招募起止、入库截点、完成观察截点、各层随访与封顶、洗脱期长度及固定分层权重。

## 业务规则和交付

对每个订单先在 seen_tick 不大于 close_seen 中取最高 revision，再以更正后的 alias 和 placed_tick 找账号。曝光也按其自身时间找账号。别名关系限生效区间左闭右开且登记不晚于 close_seen，取 recorded 最大、account 字典序最小；无匹配保留 alias 字面，仅处理能找到账号的记录。只看招募区间左闭右开内的曝光。账号首曝按时间、曝光 ID 升序。租户分配按首曝时间及已知 active 区间，取 recorded 最大、arm 字典序最小。

每账号按以下首个满足项分类：无曝光 unexposed；无租户分配 unassigned；招募期间看到两组 crossover；首曝组与分配不符 mismatch；首曝加本层随访长度大于 complete_through 为 right_censored；首曝前 `[首曝-washout,首曝)` 有任一可见正金额订单为 preexisting；其他 enrolled。各账号的随访只取 `[首曝,首曝+followup[层])`，该区间所有订单含负值及零。原金额之和为 gross，gross 严格大于零计转化，adjusted 为 gross 压在 0 到本层 cap 的区间。

每层每组以租户为单位：先聚合租户的入选用户 n、converted、gross、adjusted；租户转化率为 converted/n，封顶收益率为 adjusted/n。组内对租户率等权平均（不按租户人数），组间用 B 减 A，最后按固定层权重除总权重后加权。夹具保证每层两组有入选租户。用最简分数记结果。

输出 `status`（账号到分类）；`enrolled`（入选账号到 `{first,tenant,arm,stratum,orders,metrics}`，first 必须是首曝行的 exposure_id 字符串（如 e1），不是 tick；orders 为随访期间订单 ID 升序，metrics 为 `{n,converted,gross,adjusted}`）；`cluster_ledger`（层到组到租户到同字段指标）；`effects`（`conversion_lift` 和 `capped_cents_lift` 均为 [最简分子,正分母]）。另输出 `leave_one_tenant_out`：每个有入选账号的租户 ID 到移除该租户全部账号后重算的 effects 对象；原分层权重不改。若任一层的任一组失去最后一个租户，两个估计都输出 null，不重分配权重。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
