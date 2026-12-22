# 带跨组剔除与迟到退款的实验结案

## 工作场景与目标

产品团队要发布一次分层 A/B 实验的固定窗口结果。日志里有跨组曝光、同刻重复、迟到修订及边界订单，不能直接按最后一次曝光或总人数粗算。

## 可用资料

- `inputs/accounts.json`：账号到实验分层。
- `inputs/exposures.json`：`[exposure_id, account, tick, arm]`。
- `inputs/orders.json`：`[order_id, account, placed_tick, seen_tick, revision, net_cents]`。修订可改订单时间和净金额。
- `inputs/experiment.json`：招募区间、随访长度、关账可见时间和固定目标权重。

## 业务规则和交付

仅用招募区间左闭右开内的曝光。同账号无曝光标 `not_enrolled`，同时看过 A、B 标 `crossover`，两者都剔除。其余账号采用 `(tick, exposure_id)` 最小曝光。

各订单先在 `seen_tick <= close_seen` 的修订中取最高 revision，再看是否属于该账号的随访区间 `[首曝tick, 首曝tick + followup_ticks)` 且净金额严格大于零。满足才计入净金额，一个账号有任何入选订单即转化。所有入选账号都进分母。分层估计量为各层内 B 转化率减 A 转化率，再用固定目标权重（除以权重总和）加权。输出最简分数，分母为正，不取近似；数据保证每层两个组都有入选账号。

交付 `enrolled`（入选账号到 `{event,arm,stratum,tick}`），`excluded`（剔除账号到原因），`attribution`（入选账号到 `{net_cents,orders}`，订单 ID 升序），`strata`（层到 A/B 的 `{n,converted,net_cents}`），`adjusted_lift`（`{numerator,denominator}`）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
