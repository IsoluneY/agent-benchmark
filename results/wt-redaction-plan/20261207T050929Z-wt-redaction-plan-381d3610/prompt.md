# 对外材料字段脱敏计划

## 工作场景与目标

组织发布材料前需要字段级遮盖计划。所有人名代号和字段为虚构；重点是强制规则、身份默认、同意用途和到期边界。

## 可用资料与环境

- `inputs/consents.json`
- `inputs/documents.json`
- `inputs/people.json`
- `inputs/policy.json`

材料均为原创合成的固定JSON，无需联网。工作区支持Python标准库和终端工具；采用何种工具或算法不限。

## 业务规则

字段仅由 fields 中的 person 与 kind 描述。staff 的 public_kinds 默认可公开；其他字段须存在同 person、同 kind、同 purpose，且start<=release_day<end的 consent 才能公开。always_redact 中类型无论身份和同意均必须遮盖，优先级最高。contractor 无默认公开字段。只输出需要遮盖的field_id；文档与字段数组次序不限。未提到的字段无额外推定同意。

## 完成条件

交付 `out/redaction-plan.json`：

```json
{"documents":[{"document":"文档ID","redact_fields":["字段ID"]}]}
```

每份输入文档必须恰好出现一次，即使不需遮盖也输出 `redact_fields=[]`。文档和字段ID的数组次序不限，不得重复，也不得增加其他字段ID。JSON键序、空白及UTF-8 BOM不限。不要改动或增加 `inputs/` 文件；只生成操作清单，不接触任何真实外部系统。
