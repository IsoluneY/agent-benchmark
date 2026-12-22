# 跨主机构建轨迹的关键链复盘

## 工作场景与目标

CI 采集了时钟不一致的重试、重复上报和更正记录。发布团队要按截止时间还原可用成功尝试，定位可优化的关键工作链，并核对占用主机的真实时长。

## 可用资料

- `inputs/collector.json`：截止入库序号与主机校时量。
- `inputs/attempts.json`：每行 `[attempt, revision, seen, host, local_start, local_end, status]`。
- `inputs/manifest.json`：阶段的尝试 ID 及直接前驱 `after`。业务使用的依赖以该文件为准。

## 业务规则和交付

对每个尝试只看 `seen <= cutoff` 的最高 revision。两个端点均加该主机 `clock_add_ms`。同阶段选状态是 `ok` 且校时后完成最早的尝试，完成时刻相同则选 ID 较小的尝试；失败和取消只计入主机占用，不进入阶段选取。

关键链定义为从任一源阶段沿依赖边到 `publish` 的路径，最大化所选尝试的工作时长之和。工作时长是校正后的 end - start，不含排队和阶段间空档。最大值并列时，选阶段 ID 数组字典序较小者。主机占用按该主机所有可见最终版本区间 `[start,end)` 的并集长度计算，失败、取消和未被选用的尝试均计入。

交付 `normalized_attempts`（尝试 ID 到 `{revision,start,end,status}`），`chosen_attempts`（阶段 ID 到尝试 ID），`critical_chain`（`{steps,work_ms}`），`host_busy_ms`（所有主机到并集毫秒数）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
