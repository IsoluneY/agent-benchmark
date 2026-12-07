# 部署事务回滚题说明

## 出题动机与来源

部署系统的最终版本正确不代表历史操作正确：失败事务若只撤销最后一个字段，可能泄漏中间状态，使本应拒绝的下一事务通过。任务要求同时交付服务版本和有序审计，观察完整依赖校验与事务回滚。

材料为本课程原创合成场景，改编自先前离线候选 EF40；不包含真实服务、账户或部署动作。题面、程序与验证使用 Codex 辅助；不将 AI 分工虚构为成员贡献。当前 revision 为 2。

## 验收设计与独立核算

参考解只从 `inputs/` 重放计算，评分器独立使用逐事务核对结果，不导入参考程序、不执行提交代码。t1提交auth2；t2健康失败，api与ui必须一起回滚；t3仅升ui2但缺api2而拒绝；t4同时升级api2与ui2后提交；t5降auth1会破坏未改动api的依赖而拒绝；t6再次尝试降auth1，且健康检查失败，两种拒绝条件同时成立，按公开优先级应为health。最终全为版本2，提交t1/t4，回滚t2-health、t3-dependency、t5-dependency、t6-health。

固定核算与参考实现均由同一 AI 辅助编写流程完成；评分器实现互不导入，不代表已经经过真人交叉审核。

关键反例在t2只回滚最后一项ui，遗留api2，导致t3错误提交。最终版本仍全为2，事务覆盖也完整，但 `transaction_audit` 拒绝。这检验审计是否捕获最终状态隐藏的部分回滚问题。CSV顺序和JSON对象键顺序无关；事务数组则必须保留实际seq执行顺序。所有输入字节应保持不变。

## 修订记录

revision 1的健康失败事务依赖有效，未实际区分健康与依赖原因优先级。独立AI审查后，revision 2追加同时健康失败且依赖非法的t6，并自然打乱输入文件行序；规则不变，补齐优先级与顺序边界。原题完整保留于[revision 1快照](../../docs/members/wutian/revisions/wt-deployment-rollback/revision-1/)。该修订发生在真实模型运行之前，不把修订前构建检查当作新版本正式基线。

## 作者验证

- `python -X utf8 bench.py check wt-deployment-rollback`：revision 2已实际执行，`verified: true`；参考解4/4，关键反例3/4，`transaction_audit`失败。
- 有效格式变体、部分回滚、顺序错误及异常结构测试见 `tests/test_wutian_c.py`。
- 真实基线已完成并归档，状态、得分和共享证据见下方运行记录；离线参考解验证与模型成绩分开统计。

复现：`python -X utf8 bench.py baseline wt-deployment-rollback`，将真实运行目录用 `bench.py export` 归档，保留正常失败与修订记录。

<!-- WT_LIVE_RESULTS_START -->
## 真实 Pi/DeepSeek 基线

- 题目 revision 2；本题一次真实试跑，无模型失败后重试选优。
- 运行状态 `completed`；产物评分 **4/4**；整题通过 `true`。
- Pi 1.5.0；配置目标 `deepseek-v4.1-flash-1017`，实际接口和响应别名 `deepseek-flash`；high，128次请求／300秒预算。返回证据未确认不可变服务端快照。
- 实际请求 3 次，工具调用 2 次，运行 elapsed_seconds 为 9.453 秒。
- 调用开始时间（UTC）：`2026-12-07T05:10:56+00:00`。
- [完整共享运行证据](../../results/wt-deployment-rollback/20261207T051056Z-wt-deployment-rollback-f174ec25)，包含配置、评分、请求记录、压缩轨迹和实际工作区。
- 运行代码提交 `584d36d3ac47082c1412350b4cdb6de396937766`；运行时整题 SHA256：`d184508be610e858bfc559ffed79d597108cead17ac33253e8bc61fb47090800`。
- 真实产物经可信评分器独立复评，结果一致。此后只在README登记结果，未改题面、输入、参考程序、评分器或题目revision；运行时哈希和原始记录保留。
<!-- WT_LIVE_RESULTS_END -->
