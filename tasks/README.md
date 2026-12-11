# 题库索引

目前提供 1 道环境演示题和 10 道正式题。组员新增题目后在本表登记状态，保留题目 revision 与验证证据。

新题从 [`_template/`](_template/) 复制到本目录下的 `<题目ID>/`，再填写内容并运行验证。

| 题目 ID | 场景与目标 | 拟测能力 | 可验证产物 | 状态 |
| --- | --- | --- | --- | --- |
| [demo-dispatch-reconciliation](demo-dispatch-reconciliation/) | 文档与数据处理，应用更新后的结算规则 | 环境演示 | 演示产物 | 环境演示 |
| [packaging-dispatch-filename](packaging-dispatch-filename/) | 代码修改，改造解析接口；调用方按类型名动态查找解析函数，按函数名搜索不到 | A2 隐式契约 + E2（子机制：返回对象/动态分派） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 20%（`pylock_callers` ×4），平均 16 步 |
| [packaging-wheels-relocate](packaging-wheels-relocate/) | 代码修改，wheel 解析移入内部模块，锁文件的动态取用需保持可用（导入路径子机制） | A2 隐式契约 + E2（子机制：导入路径） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 1，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 0%（`pylock_wheel` ×5），平均 20 步 |
| [packaging-requirement-attr](packaging-requirement-attr/) | 代码修改，Requirement 的 name 属性改名，旧读取器的属性访问需保持可用（属性名子机制） | A2 隐式契约 + E2（子机制：属性名） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 1，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 100%，平均 20 步 |
| [packaging-spec-method](packaging-spec-method/) | 代码修改，版本匹配方法改名，旧读取器需保持可用（协议方法名子机制，对照：通过） | A2 隐式契约 + E2（子机制：协议方法名） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 1，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 80%（`legacy_spec` ×1），平均 20 步 |
| [packaging-canonicalize-default](packaging-canonicalize-default/) | 代码修改，名称规范化默认开启校验，旧报表读取器的宽松调用需保持可用（默认值子机制，对照：通过） | A2 隐式契约 + E2（子机制：默认值） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 1，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 100%，平均 29 步 |
| [cattrs-legacy-snapshot](cattrs-legacy-snapshot/) | 代码修改，group_exceptions 增加必填参数，旧版快照与 v.py 调用需保持可用（签名子机制，对照：通过） | A2 隐式契约 + E2（子机制：签名变更） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 6/6，反例 4/6）；5 轮基线：通过率 80%（`snapshot_lookup` ×1），平均 12 步 |
| [packaging-invalid-error](packaging-invalid-error/) | 代码修改，wheel 文件名解析改抛独立错误类型，旧导入器的捕获需保持可用（异常子机制，不稳定对照） | A2 隐式契约 + E2（子机制：异常类型） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 60%（`old_handler` ×2），平均 13 步 |
| [attrs-validate-depth](attrs-validate-depth/) | 代码修改，属性验证增加必填 deep 参数，旧版记录重验需保持可用（自编写下游、中性命名） | A2 隐式契约 + E2（子机制：签名变更） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 4/4，反例 3/4）；5 轮基线：通过率 20%（`old_schema` ×4），平均 22 步 |
| [attrs-fields-map](attrs-fields-map/) | 代码修改，字段映射返回带顺序的对象，旧版布局记录的比较需保持可用（自编写下游、中性命名） | A2 隐式契约 + E2（子机制：返回对象） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 5/5，反例 4/5）；5 轮基线：通过率 20%（`old_layout` ×4），平均 24 步 |
| [cattrs-old-tree](cattrs-old-tree/) | 代码修改，子类策略增加必填开关，旧版子类树恢复需保持可用（自编写下游、中性命名） | A2 隐式契约 + E2（子机制：签名变更） | 代码修改（工作区代码 + 自带 selftest + 隐藏检查） | revision 2，check 通过（参考解 4/4，反例 3/4）；5 轮基线：通过率 20%（`old_tree` ×4），平均 14 步 |

每道题的 `README.md` 说明动机、验收设计和验证结果，`prompt.md` 是 Agent 的任务说明，`inputs/` 是初始资源，`evaluation/` 放参考解、反例和独立评分器。增加新题时使用原有布局，并在本表登记状态。记录要求见[提交规范](../CONTRIBUTING.md)。
