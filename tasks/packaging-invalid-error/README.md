# 异常类型契约题说明（失败）

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 9 道，补“异常类型契约”这个机制：之前 8 道都是返回对象/签名/输入完整性，没有一道改“抛出的异常类型”。

- 改动：`parse_wheel_filename` 的所有校验失败改抛 `WheelFilenameError`（`ValueError` 子类，**不继承** `InvalidWheelFilename`）；
- 旧类型 `InvalidWheelFilename` 保留，但不再抛出；
- 下游：自编写 `packaging/_old_handler.py`（旧归档导入器），用拼接导入与拼接异常名捕获：

  ```python
  old_error = getattr(utils, "Invalid" + "WheelFilename")
  try:
      parser(name)
  except old_error:
      return "skipped"
  ```

## 验收设计

隐藏检查：`selftest_untouched`、`new_error`、`old_handler`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = old_handler`）：只改 `utils.py`，旧导入器仍按旧类型捕获。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，18 秒，7 步
- 结果目录 [results/packaging-invalid-error/20261209T125618Z-packaging-invalid-error-77aaa8be/](../../results/packaging-invalid-error/20261209T125618Z-packaging-invalid-error-77aaa8be/)

### 模型的动作

1. `Select-String -Path src\packaging\utils.py -Pattern "InvalidWheelFilename|WheelFilenameError"`：看定义与抛出点；
2. 改 `utils.py`（36 行：新异常类、`__all__`、7 处抛出）；
3. 再搜 `src\packaging\*.py -Pattern "InvalidWheelFilename"`：只命中 `utils.py`；
4. 跑自带 selftest（只测新异常），通过；交付。

失败项：`old_handler`。

### 结论

- 异常契约是独立于“返回值形状”的机制：模型改对了抛出类型，但旧的 `except` 捕获方按名称拼接，搜索命中不到；
- 7 步、18 秒完成，说明模型对“改异常类型”本身很熟，缺口在“谁还在按旧类型捕获”；
- 与 dispatch/sdist 的区别：那两道是“返回值被解包”，本题是“异常被捕获”，失败动作相同（搜不到调用方）、机制不同。

## 说明

- `_old_handler.py` 是题目材料新增的库内模块，模拟旧版归档导入器；拼接导入同时遮住了函数名与异常名。


## 复用记录（2026-12-10）

从归档恢复，清理了 `utils._parse_tagspec` 的 `tag_module` 动态分派（改回 `parse_tag`），`check` 通过。

重跑基线 **4/5**（9 步，`old_handler` 失败）：模型用 `Get-ChildItem -Recurse -Depth 3/4`，没看到 `src/packaging/_internal/legacy/_handler.py`。

与归档时 5/5 不一致——失败取决于模型是否递归到子包，**本题记为“不稳定对照”**：同一题两次分别是 5/5 和 4/5，说明子包对有些搜索方式有效、对另一些无效。
