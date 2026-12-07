# 需求背景

我们要做的工具需要判断"两个版本约束是否可能同时满足"。调研发现 `packaging` 的 `VersionRange` 提供了区间关系判断，还有一个配套的枚举类型。

已知信息：

- 仓库：`pypa/packaging`
- 相关名称：`VersionRange.relation`、`RangeRelation`
- 这个能力是在 2026 年的某个版本里加的，由一个独立 PR 引入

待补：PR 编号、标题、改动文件清单。
