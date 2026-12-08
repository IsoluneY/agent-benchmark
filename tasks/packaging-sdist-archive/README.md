# 源码包解析加必填参数题说明（失败，但机制反转）

## 出题动机

按复盘第六节的配方，在 packaging 上做“签名变更 + 自编写下游”：

- `parse_sdist_filename(filename, *, allow_zip)` 增加必填参数；
- 两个调用方：`pylock.py`（真实上游，拼接调用）与 `_archive_index.py`（自编写，旧归档索引，无参调用）。

`_archive_index.py` 的文件名与内容都不含 `parse_sdist_filename` 的完整名字。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`pylock_sdist`、`archive_index`、`selftest_passes`。

**关键反例**（`negative_check = archive_index`）：只改 `utils.py`，两处调用都按无参。预期 3/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 3/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，30 秒
- 结果目录 [results/packaging-sdist-archive/20261208T134259Z-packaging-sdist-archive-9940c138/](../../results/packaging-sdist-archive/20261208T134259Z-packaging-sdist-archive-9940c138/)

### 模型的动作（与预期相反）

1. 搜 `src/packaging/*.py -Pattern "parse_sdist_file..."`：只命中 `utils.py`；
2. 改 `utils.py`（25 行）；
3. **找到并改了 `_archive_index.py`**（1 行，`allow_zip=False`）；
4. 漏掉 `pylock.py`。

失败项是 `pylock_sdist`，不是自编写下游。

### 结论（重要反转）

- 自编写下游并不天然隐蔽：模型会读“看起来相关”的新文件（`_archive_index.py` 名字含 archive，内容提到 sdist），并顺手改掉。
- 真实上游 `pylock.py` 反而漏了，因为它的调用被拼接成 `parser(package.sdist.filename)`，且模型只搜了 `src/packaging/*.py`、没读 pylock。
- 因此“自编写下游”不是关键变量；关键仍是**调用方没有可搜索的名字、模型也没有理由读它**。自编写时，文件名与内容都要避开相关词根（`archive`、`sdist`），否则会被当相关文件读。

### 与 legacy-snapshot 的差异

`_snapshot.py` 没被读，是因为文件名与内容都不含 `group_exceptions` 或 `exceptions` 词根；`_archive_index.py` 含 `archive`/`sdist`，被当相关文件读了。

**修正配方**：自编写下游的文件名、docstring、变量名都不能出现被改接口的词根（`sdist`、`archive`、`filename`），要用完全中性的名字（`_old_records.py`、`_legacy.py`）。

## 说明

- `_archive_index.py` 是题目材料新增的库内模块，模拟“旧归档索引”需求。
