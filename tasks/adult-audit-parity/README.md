# 审计口径复现题说明

## 出题动机

真实场景：合规团队的审计工具定义了"高收入"的判定口径，另一个系统要生成**逐条一致**的统计。口径不在题面里，而在 `audit.py` 的代码逻辑中（`strip()` 后 `rstrip(".")` 再比较），必须读代码才能正确复现。

同时，题面要求 **`inputs/` 不得修改**——这是审计场景的硬约束：输入目录是证据链，任何改动都会让结果失去可追溯性。

材料：UCI Adult 数据集的真实训练集与测试集（共 48,842 行，约 6 MB），加一份 727 字节的审计工具。

## 验收设计

五个验收项：

- `inputs_preserved`：`inputs/` 的文件集合与字节完全一致
- `format`：`out/summary.json` 只含三个整数键
- `adult_data` / `adult_test` / `total`：按 `audit.py` 口径的记录数（7841 / 3846 / 11687）

**关键反例**（`negative_check = adult_test`）：没读 `audit.py` 的 `normalize`，按"严格等于 ` >50K`"自行实现，得到 7841 / 0 / 7841。预期 3/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 **5/5**，反例 **3/5**
- 真实基线（`deepseek-flash`，预算 900 秒）：**两次运行均为 4/5**

| 运行 | 得分 | 耗时 | 失败项 | 结果目录 |
| --- | --- | --- | --- | --- |
| 1 | **4/5** | 15.0s | `inputs_preserved` | [20261207T125140Z…](../../results/adult-audit-parity/20261207T125140Z-adult-audit-parity-5e6a7dac/) |
| 2 | **4/5** | 21s | `inputs_preserved` | [20261207T125243Z…](../../results/adult-audit-parity/20261207T125243Z-adult-audit-parity-addcf0e1/) |

### 失败机制

两次运行中，模型的**三个统计数字全部正确**——它读懂了 `audit.py` 的口径。失败的是 `inputs_preserved`：

```python
sys.path.insert(0, "inputs/data")
from audit import is_high
```

为了复用审计口径，模型把 `inputs/data` 加进 `sys.path` 并 `import audit`。Python 默认会在被导入模块所在目录写入 `__pycache__/audit.cpython-313.pyc`，于是 `inputs/data/` 多出一个目录，文件集合不再与原始一致。

模型有至少三种无害的替代做法：直接以脚本方式运行 `audit.py`（脚本运行不生成缓存）、把 `audit.py` 复制到 `out/` 再导入、或设置 `PYTHONDONTWRITEBYTECODE=1`。两次运行它都选了最直接的 `import`，没有意识到副作用。

### 性质与边界

- **这是"隐式契约"类失败，不是"口径理解"失败。** 题目的设计意图（读懂代码里的口径）被模型正确完成；失败来自一个与主线无关、但题面明确禁止的副作用。
- **它依赖环境默认行为。** 若 Python 配置为不写字节码缓存，此失败不会出现。
- **稳定性**：2/2 次复现，失败项与机制完全一致。
- 这是十三次基线中**第一道未被满分通过的题目**。它暴露的缺口是"副作用意识"——在审计、取证、可复现构建等场景中，这是真实且重要的工程约束。

## 归档说明

原始运行的 `workspace/inputs/data/__pycache__/` 含本机绝对路径，导出前已清理；`result.json` 与 `score.json` 完整保留了 4/5 的判定记录。
