# 维护豁免后的SLA赔付审计

## 出题动机

服务商必须对重叠故障去重，并扣除已批准维护后向客户提供SLA核算。重点是半开区间、统计窗口和维护优先级。

## 材料来源与AI辅助

输入改编自本工作区2026-11-16生成的原创合成候选EF08，本次重新适配小组仓库的产物、评分和关键反例接口；没有复制公开Benchmark题面，没有真实私人数据。使用Codex辅助设计和实现，真实成员贡献须依据实际审核和提交填写。原候选的Codex预实验不能替代本仓库Pi/DeepSeek真实基线。

## 验收设计

区间核算记录（AI辅助，非真人复核）：O1/O2合并扣维护后为[5,18)、[23,35)，共25分；O4窗口内[55,70)15分，合40分；扣10分后赔30×20=600分。新增O6为api/major、[19,22)，完全被已批准维护[18,23)覆盖，故不计入事件ID集合，总分钟和赔款不变。

`evaluation/expected.json`是固定、可信、逐项复算的验收夹具；grader仅解析交付文件，不调用参考算法、不执行候选程序。参考解从公开输入计算。关键反例重复计算10分钟并同步增加赔款200分，事件范围仍正确，应被covered_minutes拒绝。

格式等价：接受JSON键序/空白/BOM与无需排序的数组置换；CSV任务接受标准引号和行序置换。整数与布尔、浮点、字符串区分；重复JSON键与重复ID拒绝。输入集合和字节必须保持不变。验收夹具仅适用于本revision固定输入，若输入变化须修订夹具并提高版本。

## 作者验证

- revision：2。
- 验证命令：`python -X utf8 bench.py check wt-sla-credit`。
- 2026-12-07 实际 check：`verified=true`；参考解 5/5，关键反例 3/5。原始返回保存于 [check-evidence.json](evaluation/check-evidence.json)。
- 评分回归：`python -X utf8 -m unittest discover -s tests -p test_wutian_a.py`，本组12项测试通过，覆盖合理格式等价、重复ID/JSON键、非整数金额、无效升级与过度遮盖等边界。
- Pi/DeepSeek真实基线：待协调者运行后追加状态、得分与 `results/wt-sla-credit/` 路径，不将参考解检查标为模型成绩。

真实基线准备与执行状态统一登记在 [个人交付记录](../../docs/members/wutian/README.md)；当前尚未声称产生Pi/DeepSeek成绩。

## revision 2 修订与留档

独立AI审核指出，revision 1虽要求counted_incidents仅包含维护扣除后仍有分钟的事件，但原输入没有一条合格故障被维护完全覆盖。revision 2添加自然维护期间的api/major故障O6=[19,22)，它位于已批准维护[18,23)内，完整扣除后不计入事件清单。原有故障、政策、统计分钟40和赔款600分均不变；新回归故意只加入O6，验证incident_scope拒绝，同时其余分钟和金额检查仍通过。此次修订在任何正式基线运行前完成，不是根据模型失败调整题目。

revision 1完整快照位于 [revision-1](../../docs/members/wutian/revisions/wt-sla-credit/revision-1/)，保留原check证据。本次核算和检查为AI辅助过程，不代表真人审核。
