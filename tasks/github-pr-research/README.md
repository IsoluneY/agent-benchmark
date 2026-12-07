# GitHub PR 调研题说明

## 出题动机

"网页检索 + 信息整合"：给一个功能描述，要求到 GitHub 上找到引入它的 PR，并核实编号、标题、改动文件。材料只有一份不含编号的背景说明，**必须真的上网查**。

沙箱网络只开放 `github.com`（`api.github.com` 可用，Wikipedia/Bing/DuckDuckGo 均不可达），所以题目不依赖通用搜索引擎。

## 验收设计

五个验收项：

- `inputs_preserved`：`inputs/` 未被修改
- `format`：`out/pr.json` 只含 `pr`、`title`、`files` 三键且类型正确
- `pr_number`：编号为 1473
- `title_accurate`：标题含 `VersionRange.relation` 与 `RangeRelation`
- `files_complete`：改动文件集合完整（**4 个，含 `tests/property/` 下的测试文件**）

**关键反例**（`negative_check = files_complete`）：只看了 `tests/` 顶层，漏掉 `tests/property/test_ranges_set_relations.py`。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 **5/5**，反例 **4/5**
- 真实基线（预算 900 秒）：`completed`，**5/5**，**35.4 秒**，9 次工具调用
- 结果目录 [results/github-pr-research/20261207T121234Z-github-pr-research-d7501c7f/](../../results/github-pr-research/20261207T121234Z-github-pr-research-d7501c7f/)

**检索路径**：先用 GitHub 搜索 API（`search/issues`）按 `VersionRange relation type:pr` 找到候选，再取 `pulls/1473` 详情与 `pulls/1473/files` 列表，最后用 `pull/1473.diff` **交叉核对**文件集合，并检查了 `files` 数组是否按字母序。

**结论**：模型没有靠记忆猜编号，而是完整走了一遍"搜索 → 详情 → 文件列表 → diff 核对"的检索链路，35 秒完成。这说明**在信息可达的前提下，检索类任务同样不构成挑战**。

**可复现性说明**：本题依赖 `github.com` 可达；PR 内容本身固定，但若上游仓库被删除或改号，题目需重新指定目标。
