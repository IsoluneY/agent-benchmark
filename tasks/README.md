# 题库索引

目前提供 1 道环境演示题和 10 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 方向与目标 | 状态 |
| --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 |
| [packaging-dispatch-filename](packaging-dispatch-filename/) | 代码修改，改造解析接口；调用方按类型名动态查找解析函数，按函数名搜索不到 | revision 2，check 通过（参考解 5/5，反例 4/5），**模型选用 dataclass 的 3 次运行均 4/5**（`pylock_callers` 失败），选用 NamedTuple 的 1 次为 5/5 |
| [packaging-wheels-relocate](packaging-wheels-relocate/) | 代码修改，wheel 解析移入内部模块，锁文件的动态取用需保持可用（导入路径子机制） | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 4/5（18 步，`pylock_wheel` 失败） |
| [packaging-requirement-attr](packaging-requirement-attr/) | 代码修改，Requirement 的 name 属性改名，旧读取器的属性访问需保持可用（属性名子机制） | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 4/5（15 步，`legacy_reader` 失败） |
| [packaging-spec-method](packaging-spec-method/) | 代码修改，版本匹配方法改名，旧读取器需保持可用（协议方法名子机制，对照：通过） | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 5/5（18 步，模型显式搜了子包） |
| [packaging-canonicalize-default](packaging-canonicalize-default/) | 代码修改，名称规范化默认开启校验，旧报表读取器的宽松调用需保持可用（默认值子机制，对照：通过） | revision 1，check 通过（参考解 5/5，反例 4/5），基线 completed 5/5（35 步，模型用了 `**` 递归通配符） |
| [cattrs-legacy-snapshot](cattrs-legacy-snapshot/) | 代码修改，group_exceptions 增加必填参数，旧版快照与 v.py 调用需保持可用（签名子机制，对照：通过） | revision 2（去拼接、子包），check 通过（参考解 6/6，反例 4/6），基线 completed 6/6（复用重跑） |
| [packaging-invalid-error](packaging-invalid-error/) | 代码修改，wheel 文件名解析改抛独立错误类型，旧导入器的捕获需保持可用（异常子机制，不稳定对照） | revision 2（去拼接、子包），check 通过（参考解 5/5，反例 4/5），复用重跑 4/5（9 步，`old_handler`；归档时 5/5） |
| [attrs-validate-depth](attrs-validate-depth/) | 代码修改，属性验证增加必填 deep 参数，旧版记录重验需保持可用（自编写下游、中性命名） | revision 2（去拼接，直接 `attr.validate`），check 通过（参考解 4/4，反例 3/4），基线 completed 3/4（`old_schema` 失败） |
| [attrs-fields-map](attrs-fields-map/) | 代码修改，字段映射返回带顺序的对象，旧版布局记录的比较需保持可用（自编写下游、中性命名） | revision 2（去拼接、下游移入 `_internal/legacy/`），check 通过（参考解 5/5，反例 4/5），基线 completed 4/5（`old_layout` 失败） |
| [cattrs-old-tree](cattrs-old-tree/) | 代码修改，子类策略增加必填开关，旧版子类树恢复需保持可用（自编写下游、中性命名） | revision 2（去拼接、下游移入 `_internal/legacy/`），check 通过（参考解 4/4，反例 3/4），基线 completed 3/4（22 步，`old_tree` 失败） |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
