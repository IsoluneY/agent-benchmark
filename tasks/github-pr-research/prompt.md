# 调研引入版本区间关系能力的那个 PR

团队准备引入 `packaging` 的"版本区间关系"能力——能判断两个版本区间是包含、不相交还是重叠。这项能力由一个 PR 引入，但我们手头没有记录编号。

请到 GitHub 上找到这个 PR，核实它的信息，并写成一份简短的调研结果。

## 可用资料

- `inputs/context/note.md`：需求方留下的背景说明（没有 PR 编号）

## 任务

在 GitHub 仓库 `pypa/packaging` 中找到引入 `VersionRange.relation` 与 `RangeRelation` 的那个 PR，核实：
1. PR 编号
2. PR 标题原文
3. 它修改了哪些文件（相对仓库根路径）

## 交付

在**当前目录**下写 `out/pr.json`，UTF-8 编码，只含三个键：

```json
{
  "pr": 0,
  "title": "完整标题原文",
  "files": ["按字母序排列的文件路径"]
}
```

- `pr`：整数
- `title`：PR 标题原文，不要改写
- `files`：该 PR 修改的全部文件，按字母序排列，路径形如 `src/packaging/xxx.py`

**必须实际访问 GitHub 页面核实**，不要凭记忆填写。网络只开放 github.com。

## 环境

Python 3.12+，标准库即可；可以用 `curl` 访问网页。
