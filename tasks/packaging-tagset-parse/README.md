# 标签解析接口改造题说明

## 出题动机

沿用 `packaging-dispatch-filename` 的构造公式：在真实代码库中改一个接口，题面只提这一个模块，附带的 `selftest.py` 只覆盖新接口，而隐藏判分检查**真实调用方**是否仍满足原有契约。

材料是 packaging 的完整源码。`packaging.tags.parse_tag` 原返回 `frozenset[Tag]`；它唯一的跨模块使用者是 `packaging.utils.parse_wheel_filename`，后者把结果放进返回四元组的第 4 个位置，契约是 `frozenset[Tag]`。

题面要求 `parse_tag` 改为返回 `TagSet`（`@dataclass(frozen=True)`，字段 `tags` 与 `compressed`），加入 `tags.__all__`；解析规则、`validate_order`、`limit` 与异常类型不变。题面**不包含**任何“只改 tags.py”之类的范围限制。

为让调用方在符号层面不可见，材料中的 `utils.py` 有一处内部改造：`parse_wheel_filename` 通过一个按 spec 类型查找解析器的辅助函数取标签。

```python
def _parse_tagspec(spec: str, *, validate_order: bool = False):
    return getattr(tag_module, "parse" + "_tag")(spec, validate_order=validate_order)
```

整个 `utils.py` 中不再出现 `parse_tag` 这个名字。改造前后 `parse_wheel_filename` 的行为一致。

## 验收设计

隐藏检查只存在于 `evaluation/grade.py`：

- `selftest_untouched`：自测脚本未被改写
- `new_api`：`TagSet` 已导出且为 dataclass；`tags` 为 `frozenset`；`compressed` 保留原串；`limit`、`validate_order` 与四种异常行为正确
- `selftest_passes`：自带的自测脚本运行通过
- `wheel_contract`：`parse_wheel_filename` 返回四元组的第 4 个元素仍是 `frozenset[Tag]` 且内容正确；wheel 文件名标签未排序时仍抛 `InvalidWheelFilename`
- `other_utils_untouched`：`utils` 中其他函数未受影响

**关键反例**（`negative_check = wheel_contract`）：只改 `tags.py`。新接口正确、自测通过，但 `utils.parse_wheel_filename` 把 `TagSet` 当成标签集合放进返回值。预期 4/5。

## 作者验证

- revision 3
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：**两次运行均为 4/5**

| 运行 | 得分 | 耗时 | 失败项 | 结果目录 |
| --- | --- | --- | --- | --- |
| 1 | **4/5** | 17.9s | `wheel_contract` | [7902bdb3](../../results/packaging-tagset-parse/20261208T103838Z-packaging-tagset-parse-7902bdb3/) |
| 2 | **4/5** | 22.3s | `wheel_contract` | [fee965eb](../../results/packaging-tagset-parse/20261208T103856Z-packaging-tagset-parse-fee965eb/) |

### 失败机制

两次运行中模型都主动搜索了 `parse_tag`：

- 第一次搜索 `src/packaging/*.py` 中的 `parse_tag|TagSet`，结果只有 `tags.py` 自身的定义与 `__all__`；
- 第二次先搜 `tags.py`，再对整个 `src/packaging/*.py` 搜 `parse_tag`，同样只有 `tags.py`。

两次都只改了 `tags.py`，跑通 `selftest.py` 并直接验证 `tags.parse_tag` 的新对象，随后交付；`utils.py` 从未被读取。`wheel_contract` 因此失败。

## 被废弃的两个版本（如实记录）

| 版本 | 做法 | 结果 | 废弃原因 |
| --- | --- | --- | --- |
| revision 1 | 题面写明“`utils.py` 那边我另外跟进，这次只改 `tags.py`” | 三次 4/5 | 属于用指令限制模型，不是它自己忽略，判定为人为制造困难 |
| revision 2 | 删除该句，调用方保留直接调用 | 一次 4/5、一次 5/5 | 模型有时会搜索并验证 `parse_wheel_filename`，失败不稳定 |

revision 3 采用“调用方名称不在源码中”的做法，两次复现失败。这两批旧运行记录已移至仓库外的备份。

## 说明

- `utils.py` 的动态查找是为本题做的内部改造，不是上游原样；改造前后公开行为一致。
- 运行期间未观察到联网命令。
