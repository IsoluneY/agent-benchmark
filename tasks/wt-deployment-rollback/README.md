# 部署事务回滚题说明

## 出题动机与来源

部署系统的最终版本正确不代表历史操作正确：失败事务若只撤销最后一个字段，可能泄漏中间状态，使本应拒绝的下一事务通过。任务要求同时交付服务版本和有序审计，观察完整依赖校验与事务回滚。

材料为本课程原创合成场景，改编自先前离线候选 EF40；不包含真实服务、账户或部署动作。题面、程序与验证使用 Codex 辅助；不将 AI 分工虚构为成员贡献。当前 revision 为 2。

## 验收设计与独立核算

参考解只从 `inputs/` 重放计算，评分器独立使用逐事务核对结果，不导入参考程序、不执行提交代码。t1提交auth2；t2健康失败，api与ui必须一起回滚；t3仅升ui2但缺api2而拒绝；t4同时升级api2与ui2后提交；t5降auth1会破坏未改动api的依赖而拒绝；t6再次尝试降auth1，且健康检查失败，两种拒绝条件同时成立，按公开优先级应为health。最终全为版本2，提交t1/t4，回滚t2-health、t3-dependency、t5-dependency、t6-health。

固定核算与参考实现均由同一 AI 辅助编写流程完成；评分器实现互不导入，不代表已经经过真人交叉审核。

关键反例在t2只回滚最后一项ui，遗留api2，导致t3错误提交。最终版本仍全为2，事务覆盖也完整，但 `transaction_audit` 拒绝。这检验审计是否捕获最终状态隐藏的部分回滚问题。CSV顺序和JSON对象键顺序无关；事务数组则必须保留实际seq执行顺序。所有输入字节应保持不变。

## 修订记录

revision 1的健康失败事务依赖有效，未实际区分健康与依赖原因优先级。独立AI审查后，revision 2追加同时健康失败且依赖非法的t6，并自然打乱输入文件行序；规则不变，补齐优先级与顺序边界。原题完整保留于[revision 1快照](../../docs/members/wutian/revisions/wt-deployment-rollback/revision-1/)。尚无真实模型成绩，不把修订前构建检查当作新版本正式基线。

## 作者验证

- `python -X utf8 bench.py check wt-deployment-rollback`：revision 2已实际执行，`verified: true`；参考解4/4，关键反例3/4，`transaction_audit`失败。
- 有效格式变体、部分回滚、顺序错误及异常结构测试见 `tests/test_wutian_c.py`。
- 真实Pi／DeepSeek作者试跑与共享结果待根任务运行和归档；本地参考解验证不视为模型成绩。

复现：`python -X utf8 bench.py baseline wt-deployment-rollback`，将真实运行目录用 `bench.py export` 归档，保留正常失败与修订记录。
