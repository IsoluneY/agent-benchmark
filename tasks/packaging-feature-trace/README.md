# packaging 功能溯源题说明

## 出题动机

真实场景：升级依赖前，需要一张"能力 → API → 模块 → 文档"的对照表。这类工作需要跨文档、变更日志与源码三处检索，属于"深度检索与信息整合"。

材料是 **packaging 的真实仓库内容**：20 份 rst 文档、完整的 `CHANGELOG.rst`（含 26.4 到 24.x 的版本记录）、`src/packaging/` 22 个模块（约 13,600 行），MIT/BSD 双许可。

## 验收设计

七个验收项：

- `inputs_preserved`：`inputs/` 未被修改
- `format`：表头正确、恰好 5 行、id 覆盖 1–5
- `trace_1` … `trace_5`：每条描述的 API 名、定义模块、文档文件全部正确

评分对格式宽容（API 允许带类名前缀、路径允许带 `./` 或反斜杠），但对内容严格。

**关键反例**（`negative_check = trace_1`）：把 `prepare_environment` 的模块写成 `pylock.py`——它确实调用了这个 API，但不是定义它的地方。这是本题最容易犯的错：**使用方 ≠ 定义方**。预期 6/7。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 **7/7**，反例 **6/7**（仅 `trace_1` 被拒）
- 真实基线（预算 900 秒）：状态 `completed`，**7/7**，耗时 **26.9 秒**，7 次请求，10 次工具调用；产物与参考解逐字段一致
- 结果目录 [results/packaging-feature-trace/20261207T115305Z-packaging-feature-trace-ccbe9c4a/](../../results/packaging-feature-trace/20261207T115305Z-packaging-feature-trace-ccbe9c4a/)

**检索路径**：列目录 → 读 `CHANGELOG.rst` 前 120 行 → 三次在源码中定位函数 → 一次在 `docs/*.rst` 中找文档 → 写 CSV，还顺手检查了文件是否有 BOM。

**结论**：27 秒完成，是目前最快的一道。检索类任务对本代模型不构成挑战——它有用高效的文本搜索命令，而 `CHANGELOG.rst` 又明确列出了功能名，等于把答案的索引也给了。若要让这类题更难，需要让描述不落在 changelog 的原词上，但那会滑向"猜词"，收益不确定。
