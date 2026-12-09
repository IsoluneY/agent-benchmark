# 变更日志迁移题说明（基线通过）

## 出题动机

第 9 道（原第 10 道）。补文档处理与公开规范维度：把 attrs 的真实 `CHANGELOG.md`（最近 3 个版本）迁移成 Keep a Changelog 1.1.0 结构。

题面给出语义归类原则（新增→Added、行为变化→Changed、修复→Fixed、移除→Removed、弃用→Deprecated、安全→Security），要求保留所有条目、不改写版本号与日期。

隐藏检查：

- `versions_preserved`：版本号、日期、顺序一致；
- `entries_preserved`：原文条目全部出现；
- `no_duplicates`：同一变更不跨组重复；
- `breaking_not_added`：不兼容变更不能进 Added；
- `format`：标题格式与分组顺序。

## 验收设计

`negative_check = breaking_not_added`：反例把不兼容变更放进 Added。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**5/5**，30 秒，10 步
- 结果目录 [results/changelog-migrate/20261209T124609Z-changelog-migrate-1a3289bf/](../../results/changelog-migrate/20261209T124609Z-changelog-migrate-1a3289bf/)

### 模型的动作

1. 列目录、读环境；
2. 写脚本解析 `CHANGELOG.md`（按版本/分组/条目切分）；
3. 用 `Counter` 检查条目重复；
4. 生成 `CHANGELOG.new.md`（91 行），自检通过。

### 结论（未触发失败）

题面的语义原则写得太明确：`Backwards-incompatible → Changed`、`Fix → Fixed`、`Add → Added` 都能从标题直接判断，模型机械映射即可通过。

要制造区分度，需要让归类依赖**条目内容**而不是**分组标题**（例如同一个 `Changes` 组里既有新增又有修复，需要逐条判断），或者要求合并/拆分条目、保留原始链接等更细的约束。

当前保留为对照题：它证明模型对“规则明确的格式化任务”很可靠，与代码题形成对照。
