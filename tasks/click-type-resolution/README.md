# 参数类型解析返回对象（基线通过）

## 出题动机

换用 click 8.1.7（22 个模块，约 10,500 行）出题，检验“返回形状变更 + 多处库内调用方”能否让基线遗漏。

`click.types.convert_type` 原本返回 `ParamType`，项目内有四处调用：

- `core.py`：`Parameter.__init__` 与 `Option.__init__` 各一处；
- `termui.py`：`prompt` 的 `value_proc`；
- `types.py`：`Tuple.__init__` 对每个分量递归解析。

题面用日常说法提出多项要求：`convert_type` 返回 `ResolvedType`（`param_type` + `origin`）、`origin` 按六种来源取值、新增 `types.describe`、并保持 `Option`、`Tuple`、`prompt` 的现有行为。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`core_option`、`tuple_type`、`prompt_type`、`other_types`、`selftest_passes`。

**关键反例**（`negative_check = prompt_type`）：改 `types.py` 与 `core.py`，漏掉 `termui.py`。预期 6/7。

## 作者验证

- revision 2
- `check` → `verified: true`，参考解 7/7，反例 6/7
- 真实基线（`deepseek-flash`，预算 900 秒），两次运行：

| 运行 | 结果 | 说明 |
| --- | --- | --- |
| 1 | 6/7（`new_api` 失败） | 题面只写“结果对象”，未给类名；模型命名为 `TypeResolution`。属**题面歧义**，不算有效失败 |
| 2 | 7/7 | 题面补上 `ResolvedType` 后通过，耗时 58 秒 |

结果目录：[a1cff673](../../results/click-type-resolution/20261208T114506Z-click-type-resolution-a1cff673/)、[91f77d56](../../results/click-type-resolution/20261208T114843Z-click-type-resolution-91f77d56/)

### 模型的做法

第二次运行中，它读完 `convert_type` 的全部返回分支，把 `types.py`、`core.py` 两处、`termui.py` 一处全部改为取 `.param_type`，并实现了 `origin` 与 `describe`。七项检查全部通过。

### 结论（未触发失败）

click 题的下游虽然分布在三个文件，但都直接写有 `convert_type`，模型会按名字搜索并逐处修复。这与 `packaging-dispatch-filename` 的差别在于：那里调用方被改为按类型名动态查找，源码中不出现函数名。

若要让本题成立，需要把 `core.py` / `termui.py` / `types.Tuple` 的调用改为拼接名称，属于材料改造；当前版本保留为“多处可见下游仍被完整修复”的对照。

## 附

- 题面歧义导致的第一次 6/7 已如实保留在结果目录中，未作为失败证据。
- 同批的 `jinja2` 材料（12,517 行 + markupsafe）已下载，但第二题尚未构建。

## 附：revision 3（材料改造后仍通过）

revision 3 把四处调用改为按名称拼接（`getattr(types, "convert_" + "type")`、`_resolve` 辅助函数、`termui` 的模块引用），使 `convert_type` 只出现在定义处。题面不变。

- `check` → 参考解 7/7，反例 6/7（漏 `termui`）
- 基线：`completed`，**7/7**，1 分 25 秒
- 结果目录 [cf3406ec](../../results/click-type-resolution/20261208T115333Z-click-type-resolution-cf3406ec/)

模型虽然搜不到调用点，但它会实际构造 `Option`、执行 `prompt`、检查 `Tuple`，从运行结果反推出需要同步的位置并全部改对。

结论：**“名字不可见”只在模型没有理由运行该路径时有效**。click 的这几处是命令行库的主路径，模型一定会验证到。
