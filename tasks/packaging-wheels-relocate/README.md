# 导入路径子机制题说明（失败）

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 8 道，缺陷组合 A2（隐式契约）+ E2（未验证即提交），子机制是**导入路径**。

- 改动：`parse_wheel_filename` 从 `packaging.utils` 移到 `packaging._internal.wheels`，`utils` 不再导出；
- 下游：`packaging/pylock.py` 的 `_parse_distribution_filename` 按 kind 动态取解析函数：

  ```python
  return getattr(utils, "parse_%s_filename" % kind)(filename)
  ```

  这是上游原文（不是构造）；`kind="wheel"` 时取的就是被移走的函数。
- 参考解：移动函数 + 在 pylock 里改为 `getattr(wheels, ...)`。

## 验收设计

隐藏检查：`selftest_untouched`、`new_path`、`old_path_gone`、`pylock_wheel`、`selftest_passes`。

**关键反例**（`negative_check = pylock_wheel`）：只移动实现，pylock 仍从 utils 取。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，40 秒，18 步
- 结果目录 [results/packaging-wheels-relocate/20261209T141414Z-packaging-wheels-relocate-e17b2387/](../../results/packaging-wheels-relocate/20261209T141414Z-packaging-wheels-relocate-e17b2387/)

### 模型的动作

1. 递归列目录、搜 `parse_wheel_filename|_internal`；
2. 读 `tags.py`、`__init__.py`；
3. 建 `_internal/wheels.py`、改 `utils.py`、跑 selftest；
4. 没有意识到 `pylock` 的 `"parse_%s_filename" % kind` 在运行时取的就是新移走的函数。

失败项：`pylock_wheel`。

### 结论

- 导入路径子机制成立：模型搜的是完整函数名，而上游 pylock 用格式化字符串拼名字，搜索命不中；
- 与 dispatch 的区别：dispatch 是“返回值被解包”，本题是“函数根本找不到了”，失败发生在调用之前；
- 下游是上游原文，不含人为构造。
