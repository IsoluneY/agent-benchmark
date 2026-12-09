# 题库索引

目前提供 1 道环境演示题和 9 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |
| [linux-log-classify](linux-log-classify/) | 数据检索，按团队口径统计登录日志事件且保持原始资料原样 | revision 1，check 通过（参考解 6/6，反例 5/6），**三次运行中两次 5/6、一次 6/6**（`inputs_preserved` 失败） |
| [changelog-migrate](changelog-migrate/) | 文档处理，把内部变更日志迁移成 Keep a Changelog 结构，语义归类与历史版本需保持一致 | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 5/5（规则明确的格式化任务） |
| [packaging-dispatch-filename](packaging-dispatch-filename/) | 代码修改，改造解析接口；调用方按类型名动态查找解析函数，按函数名搜索不到 | revision 2，check 通过（参考解 5/5，反例 4/5），**模型选用 dataclass 的 3 次运行均 4/5**（`pylock_callers` 失败），选用 NamedTuple 的 1 次为 5/5 |
| [packaging-tagset-parse](packaging-tagset-parse/) | 代码修改，改造标签解析接口；调用方按名称动态查找解析器，`parse_wheel_filename` 的返回契约必须保持 | revision 3，check 通过（参考解 5/5，反例 4/5），**基线两次均 4/5**（`wheel_contract` 失败） |
| [cattrs-legacy-snapshot](cattrs-legacy-snapshot/) | 代码修改，错误分组增加必填参数，旧版快照读取需保持可用（自编写下游） | revision 1，check 通过（参考解 6/6，反例 4/6），基线 completed 4/6 ×2（稳定） |
| [attrs-validate-depth](attrs-validate-depth/) | 代码修改，属性验证增加必填 deep 参数，旧版记录重验需保持可用（自编写下游、中性命名） | revision 1，check 通过（参考解 4/4，反例 3/4），基线 completed 3/4（36 步未发现下游） |
| [attrs-fields-map](attrs-fields-map/) | 代码修改，字段映射返回带顺序的对象，旧版布局记录的比较需保持可用（自编写下游、中性命名） | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 4/5（22 步未发现下游） |
| [cattrs-old-tree](cattrs-old-tree/) | 代码修改，子类策略增加必填开关，旧版子类树恢复需保持可用（自编写下游、中性命名） | revision 1，check 通过（参考解 4/4，反例 3/4），基线 completed 3/4（18 步未发现下游） |
| [dateutil-easter-dataclass](dateutil-easter-dataclass/) | 代码修改，复活节日期改为纯数据对象（禁止继承日期），按复活节偏移的规则需保持 | revision 2，check 通过（参考解 5/5，反例 4/5），基线 completed 5/5（参数名含 `easter` 暴露下游） |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
