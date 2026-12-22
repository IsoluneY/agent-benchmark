# 多版本构建证据链、双交付端与共最优审计

## 工作场景与目标

发布系统允许重试阶段、复用同标号构件和共用执行泳道。审计要在正常、主机不可用、后续更正三个观察面上恢复可行发布组合，并记录所有同样优的替代尝试。

## 可用资料

- `inputs/manifest.json`：拓扑顺序与阶段前序、两个最终交付端、各时钟域修正量、发布主机到消费主机的交接延迟。
- `inputs/attempts.json`：尝试 ID、步骤 step、版本 rev、报告 seen、运行主机与时钟域、泳道、生成标识 output、上游读取标识 reads、运行起讫与产物发布时点 announced、风险分 risk。
- `inputs/views.json`：各观察面能看到的记录截点与不可用主机。

## 业务规则和交付

分别处理每个观察面。对尝试 ID，先在 seen 不大于 known 的行中取 rev 最大的整行，再排除状态不为 ok 或主机不可用的行。起点、终点、announced 都加该记录的时钟域修正量，勿用运行主机代替 clock。visible_candidates 列出通过这一步的候选，即使后来依赖不匹配。

每步选一个尝试，且为全部步骤作选择。若 A 是 B 的上游，B 的 reads[A] 必须等于所选 A 的 output，而且 A 的校正 announced 加两机的跨机延迟不晚于 B 的校正 start。多个下游须共享同一个上游尝试。相同标识可由不同尝试产出。不同步骤如果选在同一 lane，校正后的 [start,finish) 不可相交（端点相接可以），不同 lane 可重叠。

先最小化两个交付端里较晚的校正 finish；其次最小化所有选中 risk 的和；其次最小化所有选中工作时间 finish-start 的和。此时把三项都相同的可行全量选择都算作共最优，报告组合数与每步在这些组合里出现过的尝试 ID。winner 只从共最优组合中按步骤 ID 升序排列的尝试 ID 数组取字典序最小者，勿因此丢弃其他共最优。

三个观察面 ID 各是一个顶层对象，分别含 `{visible_candidates,winner,cooptimal_count,cooptimal_attempts}`。两个候选映射都按步骤 ID 到尝试 ID 升序数组。 `winner` 含 `{finish,risk,work,selected}`，selected 是步骤到尝试 ID。若无可行组合，winner 为 null，共最优数量为 0、候选映射 cooptimal_attempts 为空对象，visible_candidates 照常输出。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
