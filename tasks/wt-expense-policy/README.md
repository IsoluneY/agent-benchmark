# 跨币种差旅报销审核交接包

## 出题动机

财务需要将多币种申请、审批名单与每日额度合并成可支付交接包。重点是先去重再判断审批与类别，以及换算后逐人逐日限额。

## 材料来源与AI辅助

输入改编自本工作区2026-11-16生成的原创合成候选EF06，本次重新适配小组仓库的产物、评分和关键反例接口；没有复制公开Benchmark题面，没有真实私人数据。使用Codex辅助设计和实现，真实成员贡献须依据实际审核和提交填写。原候选的Codex预实验不能替代本仓库Pi/DeepSeek真实基线。

## 验收设计

核算记录（AI辅助，非真人复核）：C01=1200；C02原720但当日餐费只余300；C03酒店封顶8000；C04排除、C05重复、C06未批均0；C07=7200；C08未批但占用R8，故已批C09仍重复；C10是同日餐费额度耗尽后的合法paid0；C11为EUR2×7.25=14.50分，四舍五入为15分。总16715分。paid6（含C10的0金额）、duplicate2、unapproved2、excluded1。

`evaluation/expected.json`是固定、可信、逐项复算的验收夹具；grader仅解析交付文件，不调用参考算法、不执行候选程序。参考解从公开输入计算。关键反例把C02按换算720分全付，且同步修改汇总保持内部一致，仍应被daily_limits拒绝。

格式等价：接受JSON键序/空白/BOM与无需排序的数组置换；CSV任务接受标准引号和行序置换。整数与布尔、浮点、字符串区分；重复JSON键与重复ID拒绝。输入集合和字节必须保持不变。验收夹具仅适用于本revision固定输入，若输入变化须修订夹具并提高版本。

## 作者验证

- revision：2。
- 验证命令：`python -X utf8 bench.py check wt-expense-policy`。
- 2026-12-07 实际 check：`verified=true`；参考解 5/5，关键反例 3/5。原始返回保存于 [check-evidence.json](evaluation/check-evidence.json)。
- 评分回归：`python -X utf8 -m unittest discover -s tests -p test_wutian_a.py`，本组12项测试通过，覆盖合理格式等价、重复ID/JSON键、非整数金额、无效升级与过度遮盖等边界。
- Pi/DeepSeek真实基线：待协调者运行后追加状态、得分与 `results/wt-expense-policy/` 路径，不将参考解检查标为模型成绩。

真实基线准备与执行状态统一登记在 [个人交付记录](../../docs/members/wutian/README.md)；当前尚未声称产生Pi/DeepSeek成绩。

## revision 2 修订与留档

独立AI审查发现revision 1虽声明了舍入、拒绝后receipt仍占用、额度耗尽仍paid三条规则，但原7笔固定输入没有实际触发这些边界。revision 2保留原有业务记录，并添加自然的后续申请C08-C11：未批申请和同票重提、额度耗尽后的额外餐费、两欧分产生14.50人民币分的舍入。规则目标不变，题面明确0.5分的取整口径；本次不是依据模型失败择题，尚无Pi/DeepSeek真实基线。

revision 1完整题目快照由协调者保留在 [revision-1](../../docs/members/wutian/revisions/wt-expense-policy/revision-1/)。该快照保留当时check返回，不静默替换旧版本证据。revision 2夹具由逐项核算更新、参考程序独立重算后再次check；新增回归故意提交“14分”“C09重复支付”“C10改为excluded”并检查拒绝。核算与审核均为AI辅助过程，不代表独立真人复核。

revision 2冻结前的格式验收核对：CSV的非负十进制整数允许前导零（如001200），按整数1200比较；负号、正号和小数点仍拒绝。该修正与题面语义一致，不改变业务结果或revision编号，已加入等价格式回归。
