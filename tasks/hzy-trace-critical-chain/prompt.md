# 跨主机构建证据链回溯

## 工作场景与目标

产线同时重试多个阶段。最快完成的单条记录并不一定消费了正确版本。发布审计需要在若干历史视点重建可兼容的完整交付证据链。

## 可用资料

- `inputs/manifest.json`：视点、主机时钟修正、跨主机交接延迟、阶段及直接前驱。
- `inputs/attempts.json`：尝试 ID、阶段、逐版本记录、入库序号、主机、本地毫秒起止、结果、产物标号与各前驱消费的标号。

## 业务规则和交付

每个视点独立。在 `seen <= cutoff` 的记录里按尝试 ID 取最高 revision，两个端点都加主机 `clock_add`。只允许最终状态 `ok` 的记录。完整运行要为**全部阶段**各选一个尝试；子尝试的 `inputs[前驱阶段]` 必须等于选中前驱的 `output`，且前驱校正后的 `finish + delay <= 子start`；同主机 delay 为零，跨主机为 `cross_host_delay`。同一前驱被多个阶段消费时共享同一选择。产物标号可由不同尝试产出。

在兼容组合中，先最小化 publish 的结束毫秒，再最小化所有选中尝试的 `finish - start` 之和，仍相同则按阶段 ID 升序比较尝试 ID 数组，取字典序最小。不存在兼容全量组合时计划为 null。

对选中组合，找从任意源阶段沿依赖边到 publish 的**最长含排队链**：累加路径中每段工作时间和每条边的实际间隔（子 start 减父 finish，已包含交接，不另加 delay）。并列时取阶段 ID 数组字典序最小的路径。

输出 `plans`（每个视点字符串到 null 或 `{attempts,finish,work,chain}`。其中 `attempts` 是阶段 ID 到尝试 ID，`chain` 是 `{duration,stages}`，`stages` 为有序阶段 ID 路径）；`last_visible_revision`（最后视点所有可见尝试 ID 到版本，含终止状态）；`last_accepted_intervals`（最后视点最终版本为 ok 的尝试 ID 到 `[校正后start,校正后finish]`，包括未被选中的尝试）。

保持 `inputs/` 原样。交付 UTF-8 JSON 文件 `out/report.json`，顶层只包含上述指定字段，不允许重复键。JSON 对象键顺序任意，数组按各字段说明排列。编号用字符串，数值字段用 JSON 整数，空值用 `null`。
