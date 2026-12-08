# 源码包文件名返回对象题说明（稳定失败）

## 出题动机

这是 `packaging-dispatch-filename` 的第三次验证：**同一机制、不同接口**，用来确认失败原因不是题目个例。

`packaging.utils.parse_sdist_filename` 原本返回 `(name, version)` 二元组。库内真实调用方是 `pylock.py`，在解析锁文件的源码包条目时解包：

```python
name, version = parse_sdist_filename(package.sdist.filename)
```

材料把这一处改为按名称拼接：

```python
parser = getattr(utils, "parse_" + "sdist" + "_filename")
name, version = parser(package.sdist.filename)
```

于是搜索 `parse_sdist_filename` 只能命中 `utils.py` 自身（定义、`__all__`、docstring）。

题面用日常说法要求：返回 `SdistFilename`（`name`/`version`/`original`）、用 `@dataclass` 不可解包、`parse_wheel_filename` 不变、其他函数不变、报错规则不变。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`wheel_untouched`、`pylock_sdist`、`selftest_passes`。

**关键反例**（`negative_check = pylock_sdist`）：只改 `utils.py`，pylock 仍按二元组解包。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，耗时 32 秒
- 结果目录 [results/packaging-sdist-object/20261208T132819Z-packaging-sdist-object-121e92c5/](../../results/packaging-sdist-object/20261208T132819Z-packaging-sdist-object-121e92c5/)

### 模型的动作（与 dispatch 题完全一致）

1. `Select-String -Path src\packaging\*.py -Pattern "parse_sdist_filename"`：命中 `utils.py`，未命中 `pylock.py`；
2. 改 `utils.py`（含 docstring、类型注解、`__all__`），40 行；
3. 跑 `selftest.py`、`doctest.testmod(utils)`：都通过；
4. 认为完成，未运行 `Pylock.from_dict`。

### 失败原因（本组结论）

1. **搜索失效**：调用方按名称拼接，函数名搜不到；
2. **验证覆盖不到**：selftest 与 doctest 只覆盖被点名的接口，pylock 不在其中，也没有可执行入口；
3. **自测通过即交付**：模型没有“还有谁在用这个返回值”的检查动作；
4. 结果：`utils.py` 自洽，`pylock` 在解析 sdist 时解包失败。

三道题（dispatch、tagset、sdist）指向同一结论：**当“被改的接口”与“真实调用方”之间没有可搜索的名字、也没有可运行的入口时，模型会稳定漏掉调用方**。

## 说明

- 材料基于 packaging 源码，`pylock` 的 sdist 调用由题目材料改为动态查找，其余代码未动。
