# 对外材料字段脱敏计划

## 出题动机

组织发布材料前需要字段级遮盖计划。所有人名代号和字段为虚构；重点是强制规则、身份默认、同意用途和到期边界。

## 材料来源与AI辅助

输入改编自本工作区2026-11-16生成的原创合成候选EF15，本次重新适配小组仓库的产物、评分和关键反例接口；没有复制公开Benchmark题面，没有真实私人数据。使用Codex辅助设计和实现，真实成员贡献须依据实际审核和提交填写。原候选的Codex预实验不能替代本仓库Pi/DeepSeek真实基线。

## 验收设计

核算记录（AI辅助，非真人复核）：D1遮盖f2强制邮箱、f3到期同意、f4用途不符；D2遮盖g1薪资、g3到期同意。f1/f5/g2允许公开，不得过度遮盖。

`evaluation/expected.json`是固定、可信、逐项复算的验收夹具；grader仅解析交付文件，不调用参考算法、不执行候选程序。参考解从公开输入计算。关键反例把结束日期当包含，移除f3和g3；仍遮盖强制类型，应被consent_validity拒绝。

格式等价：接受JSON键序/空白/BOM与无需排序的数组置换；CSV任务接受标准引号和行序置换。整数与布尔、浮点、字符串区分；重复JSON键与重复ID拒绝。输入集合和字节必须保持不变。验收夹具仅适用于本revision固定输入，若输入变化须修订夹具并提高版本。

## 作者验证

- revision：1。
- 验证命令：`python -X utf8 bench.py check wt-redaction-plan`。
- 2026-12-07 实际 check：`verified=true`；参考解 5/5，关键反例 3/5。原始返回保存于 [check-evidence.json](evaluation/check-evidence.json)。
- 评分回归：`python -X utf8 -m unittest discover -s tests -p test_wutian_a.py`，本组8项测试通过，覆盖合理格式等价、重复ID/JSON键、非整数金额、无效升级与过度遮盖等边界。
- 真实基线已完成并归档，状态、得分和共享证据见下方运行记录；离线参考解验证与模型成绩分开统计。

真实基线准备与执行状态统一登记在 [个人交付记录](../../docs/members/wutian/README.md)；该记录现已包含真实Pi/DeepSeek结果。

<!-- WT_LIVE_RESULTS_START -->
## 真实 Pi/DeepSeek 基线

- 题目 revision 1；本题一次真实试跑，无模型失败后重试选优。
- 运行状态 `completed`；产物评分 **5/5**；整题通过 `true`。
- Pi 1.5.0；配置目标 `deepseek-v4.1-flash-1017`，实际接口和响应别名 `deepseek-flash`；high，128次请求／300秒预算。返回证据未确认不可变服务端快照。
- 实际请求 5 次，工具调用 7 次，运行 elapsed_seconds 为 14.0 秒。
- 调用开始时间（UTC）：`2026-12-07T05:09:29+00:00`。
- [完整共享运行证据](../../results/wt-redaction-plan/20261207T050929Z-wt-redaction-plan-381d3610)，包含配置、评分、请求记录、压缩轨迹和实际工作区。
- 运行代码提交 `584d36d3ac47082c1412350b4cdb6de396937766`；运行时整题 SHA256：`55a2f36a7776bf1c68867bdc3653d463a477aaca24fdd4a4c99a9731076ffaa8`。
- 真实产物经可信评分器独立复评，结果一致。此后只在README登记结果，未改题面、输入、参考程序、评分器或题目revision；运行时哈希和原始记录保留。
<!-- WT_LIVE_RESULTS_END -->
