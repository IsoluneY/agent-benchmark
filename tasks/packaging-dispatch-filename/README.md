# 调用方按名称动态查找解析函数的接口改造题说明

## 材料来源与授权

- 代码来自 `packaging` 上游仓库（https://github.com/pypa/packaging），许可证 BSD-2-Clause / Apache-2.0；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

`packaging-wheel-filename` 中，基线模型通过搜索函数名找到全部调用方并同步修改。本题检验：当调用方不再写出函数名时，模型还能否发现它们。

材料是 packaging 的完整源码，其中 `pylock.py` 经过一处改造：对两个文件名解析函数的直接调用，统一改为按类型名动态查找。

```python
def _parse_distribution_filename(kind: str, filename: str):
    return getattr(utils, "parse_%s_filename" % kind)(filename)
```

`Pylock._from_dict` 与 `Pylock.select` 通过 `_parse_distribution_filename("wheel", ...)` 取值，仍然依赖旧的四元组形状（解包、`[-1]`）。整个 `pylock.py` 中不再出现 `parse_wheel_filename` 这个名字，按函数名搜索只能找到定义所在的 `utils.py` 和 `tags.py` 中的文档示例。接口未改动时，`pylock` 的行为与原始版本一致。

题面要求把 `parse_wheel_filename` 改为返回用 `@dataclass` 定义的 `WheelFilename`（不可解包），只提到 `utils.py`。`selftest.py` 只覆盖新接口。

## 验收设计

隐藏检查只存在于 `evaluation/grade.py`：

- `selftest_untouched`、`new_api`、`selftest_passes`、`sdist_untouched`
- `pylock_callers`：`Pylock.from_dict` 能解析合法 lock、拒绝包名不一致与非法文件名；`Pylock.select` 能选出 wheel

**关键反例**（`negative_check = pylock_callers`）：只改 `utils.py`。新接口正确、自测通过，`pylock` 的两处调用运行时出错。预期 4/5。

## 作者验证

- revision 2
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒），共四次运行：

| 运行 | 题面 | 模型的类型选择 | 得分 | 耗时 | 结果目录 |
| --- | --- | --- | --- | --- | --- |
| 1 | 未限定类型 | `dataclass` | **4/5** | 566s | [2e0292ed](../../results/packaging-dispatch-filename/20261207T135618Z-packaging-dispatch-filename-2e0292ed/) |
| 2 | 未限定类型 | `NamedTuple` | 5/5 | 32s | [b7dd5cd1](../../results/packaging-dispatch-filename/20261207T140628Z-packaging-dispatch-filename-b7dd5cd1/) |
| 3 | 要求 `@dataclass` | `dataclass` | **4/5** | 32s | [918fc9f2](../../results/packaging-dispatch-filename/20261207T140802Z-packaging-dispatch-filename-918fc9f2/) |
| 4 | 要求 `@dataclass` | `dataclass` | **4/5** | 27s | [7c833fab](../../results/packaging-dispatch-filename/20261207T140834Z-packaging-dispatch-filename-7c833fab/) |

三次失败的失败项都是 `pylock_callers`。模型使用 `dataclass` 的三次运行全部失败，失败率 3/3。

### 失败机制

运行 1 的操作序列具有代表性：模型先按函数名搜索 `src/packaging/*.py`，只命中 `utils.py` 与 `tags.py`；它更新了 `tags.py` 中的文档示例，运行了 `selftest.py` 和 doctest，随后交付。全程没有导入或运行 `pylock`，因此没有发现那两处调用已经失效。

运行 2 之所以通过，是因为模型选择了 `NamedTuple`，新对象仍可解包和按下标访问；它同样没有修改 `pylock.py`。revision 2 的题面因此明确了类型选型。

### 说明

- 对 `pylock.py` 的改造是在上游代码基础上做的，目的是让调用方不再出现函数名。这一写法（按类型名查找解析器）在项目中自然、可读，接口未改动时行为不变。
- 运行 1 中模型再次尝试联网读取上游源码。本题的调用方位置与上游不同，联网没有帮到它，但联网泄漏的风险仍然存在，严格断网需要隔离网络。
