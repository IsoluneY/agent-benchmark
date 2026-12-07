# 生产依赖安全升级计划

## 工作场景与目标

维护人员需要仅为生产可达依赖选择最小安全升级，不因开发包或非阻断公告扩大变更。重点是图可达性与版本区间组合。

## 可用资料与环境

- `inputs/advisories.json`
- `inputs/catalogue.json`
- `inputs/dependencies.json`
- `inputs/policy.json`

材料均为原创合成的固定JSON，无需联网。工作区支持Python标准库和终端工具；采用何种工具或算法不限。

## 业务规则

从 production_roots 沿 edges 递归求可达包，包含根；不可达开发包不处理。版本均为三个非负整数组成的 x.y.z，按整数元组比较。blocking_severities 内公告且 from<=installed<before 视为当前阻断漏洞。仅这些包需要升级：从 catalogue 选 >=installed、主版本相同、且不落入该包任何阻断公告区间的最小版本。非阻断严重度忽略。保证每个需要升级的包有候选。advisories列出当前安装版本触发的阻断公告id，公告和包行序不限。

## 完成条件

交付 `out/upgrade-plan.json`：

```json
{"upgrades":[{"package":"包名","from":"安装版本","to":"目标版本","advisories":["公告ID"]}]}
```

无须升级时 `upgrades=[]`。包行序、公告ID次序不限；每个包、每条公告不得重复。版本是三段十进制整数版本字符串。JSON键序、空白及UTF-8 BOM不限。不要改动或增加 `inputs/` 文件；不需要访问网络或安装实际依赖。
