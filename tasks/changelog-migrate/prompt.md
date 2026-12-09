# 把变更日志迁移成 Keep a Changelog 格式

`CHANGELOG.md` 目前是内部格式：版本标题带仓库链接，分组用的是 `Backwards-incompatible Changes`、`Changes` 这类内部叫法。对外发布前想统一成 Keep a Changelog 1.1.0 的结构，规范摘要放在 `docs/keep-a-changelog.md`。

请生成 `CHANGELOG.new.md`，要求：

1. 版本标题统一为 `## [版本号] - YYYY-MM-DD`，版本按时间倒序（新的在前）；
2. 每个版本下按语义分组，标题从 `Added`、`Changed`、`Deprecated`、`Removed`、`Fixed`、`Security` 里选，只写有内容的分组，组间顺序按上面列出的顺序；
3. 语义归类的原则：
   - 新增的能力放 `Added`；
   - 已有行为的变化（包括不兼容的变化）放 `Changed`；
   - 错误修复放 `Fixed`；
   - 移除的能力放 `Removed`；
   - 弃用放 `Deprecated`；
   - 安全修复放 `Security`；
4. 保留原文的所有条目，不要合并、不要删减；
5. 版本号与日期必须与原文一致，不要改写历史。

工作区里只有这一份日志需要迁移，不需要改动 `docs/` 下的规范摘要。

## 环境

Python 3.12+，仅使用标准库。
