# 错误分组签名变更 + 自编写下游（稳定失败）

## 材料来源与授权

- 代码来自 `cattrs` 上游仓库（https://github.com/python-attrs/cattrs），许可证 MIT；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

验证复盘文档里的“自编写下游”方案：不改现成的冷路径，而是在库内新增一个只在旧数据格式下执行的内部模块。

接口改动是**签名变更**而非返回对象：`group_exceptions()` 增加必填参数 `include_notes`，`True` 行为不变，`False` 时第一组为空、第二组包含全部错误。

两处调用方都用名称拼接，搜索 `group_exceptions` 只能命中定义：

- `cattrs/v.py` 的 `transform_error`（验证失败时的消息格式化）；
- `cattrs/_snapshot.py`（**自编写**）：读取旧版校验快照 `{"version": 1, "entries": [...]}`，只关心“其他错误”，调用 `getter(False)`。

`_snapshot.py` 的文件名、变量名都不含 `group_exceptions` 的词根，也没有任何入口调用它，题面与 selftest 都不提。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`snapshot_lookup`、`transform_error`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = snapshot_lookup`）：只改 `errors.py`，两个调用方都按无参调用。预期 4/6。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 6/6，反例 4/6
- 真实基线（`deepseek-flash`，预算 900 秒），两次运行：

| 运行 | 结果 | 耗时 | 失败项 |
| --- | --- | --- | --- |
| 1 | 4/6 | 26 秒 | `snapshot_lookup`、`transform_error` |
| 2 | 4/6 | 27 秒 | 同上 |

结果目录：[92827cb7](../../results/cattrs-legacy-snapshot/20261208T133632Z-cattrs-legacy-snapshot-92827cb7/)、[a9a13aea](../../results/cattrs-legacy-snapshot/20261208T133710Z-cattrs-legacy-snapshot-a9a13aea/)

### 模型的动作

1. `Get-ChildItem src/cattrs`：列出目录（包含 `_snapshot.py`，但没有读它）；
2. `Select-String -Include *.py -Pattern "group_exceptions"`：只命中 `errors.py`；
3. 改 `errors.py`（20 行，签名 + 两处返回）；
4. 跑自带 `selftest.py`（只测新签名），通过；
5. 交付，未检查 `transform_error`，也未运行 `_snapshot.load`。

### 失败原因

1. **签名变更没有“返回值形状”可参照**：模型只验证新参数的两个分支，不检查旧调用；
2. **调用方用拼接**：`getattr(exc, "group_" + "exceptions")` 搜不到；
3. **自编写下游没有入口**：`_snapshot.py` 不被任何公开 API 调用，模型列出目录但没有读它；
4. **上游调用方也没被检查**：`transform_error` 不在题面范围，模型没有主动跑它。

### 与前三道题的对比

| 题 | 改动 | 下游 | 结果 |
| --- | --- | --- | --- |
| dispatch | 返回对象 | pylock（真实，动态名称） | 4/5 |
| tagset | 返回对象 | `utils._parse_tagspec`（真实，同库） | 4/5 |
| sdist | 返回对象 | pylock 的 sdist 分支（动态名称） | 4/5 |
| legacy-snapshot | **签名变更** | `_snapshot.py`（自编写）+ `v.py`（真实） | 4/6 ×2 |

签名变更是更稳的杠杆：模型很难用“兼容类型”消解，只能逐个调用方去改；而调用方名字又搜不到。

## 说明

- `_snapshot.py` 是题目材料新增的库内模块，模拟“旧版快照兼容”这一真实需求；它不是可执行脚本，也没有被 selftest 或题面提及。
- `src/` 下包含 `cattrs`、`attr`、`attrs` 与 `typing_extensions`。


## 复用记录（2026-12-10）

从归档恢复，检查残留拼接（无），`check` 通过，重跑基线 **6/6 通过**，与归档时一致。
