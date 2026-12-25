# 前任交接说明（仅供参考，不可照搬）

`findings_draft.csv` 是 2026-11-30 当天赶工生成的静态字段草稿，既没有重放 `amendments.csv`，也没有审计日特批有效期下界与撤销机制。其已知问题包括：

1. 直接照抄正式通知括号里的 bp / 小时注解（把 30% 当成 300 bp、把 60 天当成 144 小时），没有用主文参数换算。
2. 违约金上限沿用最早的 5%（500 bp）旧线，没有执行 N-02 的收紧修订。
3. 完全漏掉 `warranty` 检查，对 `block` 也错误放行，信用代码未归一化。
4. 把合同主表当成截止日终版，未按 `(effective_date, sign_date, amendment_id)` 重放补充协议，也未排除审计截止日后的协议。
5. 只比较 `valid_until_date` 与签署日，漏掉 `valid_from_date <= audit_cutoff <= valid_until_date`，且完全未处理 `exemption_revoke`。

请以 `policy.md`、`im-log.md`、`prompt.md` 的终态口径从原始输入重新计算。不要直接修改或复用本目录草稿；`inputs/` 下所有文件均须保持原样。
