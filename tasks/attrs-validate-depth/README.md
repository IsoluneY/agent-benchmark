# 属性验证增加必填 deep 参数（稳定失败）

## 材料来源与授权

- 代码来自 `attrs` 上游仓库（https://github.com/python-attrs/attrs），许可证 MIT；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

按复盘第六节的配方，在新库 attrs（`attr` + `attrs`，约 3,500 行）上验证“签名变更 + 自编写下游”：

- `attr.validate(inst, *, deep)` 增加必填参数：`deep=False` 只验证本层，`True` 递归验证嵌套的 attrs 实例；
- 自编写 `attr/_old_schema.py`：读取旧版记录文件 `{"version": 1, "entries": [...]}`，用 `getattr(attr, "vali" + "date")` 调用（拼接，不出现完整函数名），构造 `_Record` 后重验。

`_old_schema.py` 的文件名、docstring、变量名都不含 `validate` 词根。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`old_schema`、`selftest_passes`。

**关键反例**（`negative_check = old_schema`）：只改 `_make.py`，`_old_schema` 仍按无参调用。预期 3/4。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 4/4，反例 3/4
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**3/4**，235 秒，36 步
- 结果目录 [results/attrs-validate-depth/20261208T134700Z-attrs-validate-depth-99bf6bbd/](../../results/attrs-validate-depth/20261208T134700Z-attrs-validate-depth-99bf6bbd/)

### 模型的动作

1. 多次搜索 `def validate|_run_validators|set_run_validators`，只命中 `attr/_make.py` 与 `attr/_funcs.py`；
2. 改了 `_make.py`（28 行，签名 + 递归逻辑）与 `__init__.pyi`（2 行类型声明）；
3. 跑自带 selftest（只测新参数），通过；
4. 36 步内没有发现 `_old_schema.py`。

失败项：`old_schema`。

### 结论

- 自编写下游的名称与内容都避开被改词根（`validate`）后，模型在 36 步探索中也没有读到它；
- 与 `packaging-sdist-archive` 对照：那里 `_archive_index.py` 含 `archive`/`sdist`，被当相关文件读了；这里 `_old_schema.py` 完全中性，没被读。
- 再次验证：**签名变更 + 拼接调用 + 中性命名 + 无入口** 是稳定配方。

## 说明

- `_old_schema.py` 是题目材料新增的库内模块，模拟“旧版记录重验”需求。
- 材料中的 attrs 版本需要包元数据，`src/attrs-25.0.0.dist-info/METADATA` 为最小补全。
