# 双时点更正下的阶梯用量结账

## 工作场景与目标

计量系统会重发、更正甚至作废用量。账单交接必须按关闭时可知的版本计算，每个客户使用自己的本地日、分段价和峰时附加费。

## 可用资料

- `inputs/meter.json`：每行 `[event_id, revision, arrival, account, utc_hour, units, state]`。
- `inputs/plans.json`：账户时差、基础档日额度、基础/超额档价、峰时附加价和本期抵扣分。
- `inputs/close.json`：入账截点、本地结算区间及峰时区间。

## 业务规则和交付

同事件只认 `arrival <= posted_cutoff` 的最高 revision。每条保留下来的事件用 `utc_hour + offset` 换成本地小时；结算范围与峰时范围均左闭右开。结算外事件保留在版本清单但不计价。按账户、当地日分别从零累积，日号为本地小时整除 24；日内按本地小时和事件 ID 升序。作废事件保留零价结算行且不耗额度。

每条活跃事件先在当日剩余额度内按基础价计，剩余部分按超额价计。峰时事件对全部活跃用量另加峰时附加费。价目是千分之一分。按账户合计所有事件精确金额后才做四舍五入到分，随后扣除抵扣额，最低为零。只出有结算范围内事件的账户账单。

输出 `visible_revisions`（可见事件 ID 到版本，包括结算范围外）；`event_charges`（范围内事件 ID 到 `{revision,local_day,base_units,overflow_units,charge_millicents}`）；`invoices`（账户到 `{subtotal_millicents,precredit_cents,payable_cents}`）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
