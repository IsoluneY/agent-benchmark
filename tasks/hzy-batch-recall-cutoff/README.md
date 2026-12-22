# 双截点与配方更正下的多级拼批召回

## 出题动机

质控要回溯一个既定业务日的流出库存，按报告生成时能看到的最新配方和质检结果推断需复检的批次。不同收货站点有不同阈值。 所有输入均为本题原创合成材料，可随题共享。

## 验收设计

评分器独立读取固定核算夹具，对结构、各组输出及原始输入完整性分别验收。参考解从输入重新计算，不读取验收夹具。对象顺序、缩进及其他不改变 JSON 含义的写法均可等价提交。

- `formula_revisions`：全量替换配方及知识截止
- `source_mix`：精确有理数、多路径贡献守恒与零质检清除
- `site_notices`：跨阈值、业务和登记双截点与同单退货
- `outstanding_units`：按最终站点行动量聚合

关键反例 `site_notices`：将达到阈值的等号边界误改为严格大于。

## 作者验证

- Revision 2。首轮基线全过，加入双截点、配方更正、原料加权传播和站点阈值。
- 离线验证：`check` 通过，参考解 6/6，关键反例 5/6（已拒绝）。
- 真实 Pi/DeepSeek 基线（全部尝试）：
  - revision 1，[completed，5/5](../../results/hzy-batch-recall-cutoff/20261222T161203Z-hzy-batch-recall-cutoff-158a0149/)
  - revision 2，[completed，6/6](../../results/hzy-batch-recall-cutoff/20261222T161753Z-hzy-batch-recall-cutoff-254ae152/)
