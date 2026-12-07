# 题库索引

目前提供 1 道环境演示题和 5 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |
| [tomli-dumps](tomli-dumps/) | 代码开发，为真实 TOML 库实现序列化并保证往返一致 | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 5/5（89.6s） |
| [packaging-feature-trace](packaging-feature-trace/) | 深度检索，为真实仓库的新功能建立 API / 模块 / 文档溯源表 | revision 1，check 通过（参考解 7/7，反例 6/7），基线 completed 7/7（26.9s） |
| [adult-audit-parity](adult-audit-parity/) | 数据处理，复现审计工具的统计口径且保持输入目录原样 | revision 1，check 通过（参考解 5/5，反例 3/5），**基线两次均 4/5**（`inputs_preserved` 失败） |
| [linux-log-classify](linux-log-classify/) | 数据检索，按团队口径统计登录日志事件且保持原始资料原样 | revision 1，check 通过（参考解 6/6，反例 5/6），**基线两次均 5/6**（`inputs_preserved` 失败） |
| [apache-release-bundle](apache-release-bundle/) | 工具调用，按发版流程校验样例并打出干净的发布包 | revision 1，check 通过（参考解 4/4，反例 3/4），基线两次均 4/4 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
