# 题库索引

目前提供 1 道环境演示题和 4 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |
| [adult-audit-parity](adult-audit-parity/) | 数据处理，复现审计工具的统计口径且保持输入目录原样 | revision 1，check 通过（参考解 5/5，反例 3/5），**基线两次均 4/5**（`inputs_preserved` 失败） |
| [linux-log-classify](linux-log-classify/) | 数据检索，按团队口径统计登录日志事件且保持原始资料原样 | revision 1，check 通过（参考解 6/6，反例 5/6），**三次运行中两次 5/6、一次 6/6**（`inputs_preserved` 失败） |
| [packaging-dispatch-filename](packaging-dispatch-filename/) | 代码修改，改造解析接口；调用方按类型名动态查找解析函数，按函数名搜索不到 | revision 2，check 通过（参考解 5/5，反例 4/5），**模型选用 dataclass 的 3 次运行均 4/5**（`pylock_callers` 失败），选用 NamedTuple 的 1 次为 5/5 |
| [packaging-tagset-parse](packaging-tagset-parse/) | 代码修改，改造标签解析接口；调用方按名称动态查找解析器，`parse_wheel_filename` 的返回契约必须保持 | revision 3，check 通过（参考解 5/5，反例 4/5），**基线两次均 4/5**（`wheel_contract` 失败） |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
