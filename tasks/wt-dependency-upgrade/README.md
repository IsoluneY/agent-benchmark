# 生产依赖安全升级计划

## 出题动机

维护人员需要仅为生产可达依赖选择最小安全升级，不因开发包或非阻断公告扩大变更。重点是图可达性与版本区间组合。

## 材料来源与AI辅助

输入改编自本工作区2026-11-16生成的原创合成候选EF12，本次重新适配小组仓库的产物、评分和关键反例接口；没有复制公开Benchmark题面，没有真实私人数据。使用Codex辅助设计和实现，真实成员贡献须依据实际审核和提交填写。原候选的Codex预实验不能替代本仓库Pi/DeepSeek真实基线。

## 验收设计

核算记录（AI辅助，非真人复核）：net安装1.2.0触发N1，1.3.0仍落入另一阻断区间，故最小可用1.4.0；ssl从3.0.0升3.0.2，公告S1；parser仅medium、tool不可达，均不升级。

`evaluation/expected.json`是固定、可信、逐项复算的验收夹具；grader仅解析交付文件，不调用参考算法、不执行候选程序。参考解从公开输入计算。关键反例将net目标设为1.3.0，表面修复当前N1但仍受另一公告阻断，应被safe_minimum拒绝。

格式等价：接受JSON键序/空白/BOM与无需排序的数组置换；CSV任务接受标准引号和行序置换。整数与布尔、浮点、字符串区分；重复JSON键与重复ID拒绝。输入集合和字节必须保持不变。验收夹具仅适用于本revision固定输入，若输入变化须修订夹具并提高版本。

## 作者验证

- revision：1。
- 验证命令：`python -X utf8 bench.py check wt-dependency-upgrade`。
- 2026-12-07 实际 check：`verified=true`；参考解 4/4，关键反例 3/4。原始返回保存于 [check-evidence.json](evaluation/check-evidence.json)。
- 评分回归：`python -X utf8 -m unittest discover -s tests -p test_wutian_a.py`，本组8项测试通过，覆盖合理格式等价、重复ID/JSON键、非整数金额、无效升级与过度遮盖等边界。
- Pi/DeepSeek真实基线：待协调者运行后追加状态、得分与 `results/wt-dependency-upgrade/` 路径，不将参考解检查标为模型成绩。

真实基线准备与执行状态统一登记在 [个人交付记录](../../docs/members/wutian/README.md)；当前尚未声称产生Pi/DeepSeek成绩。
