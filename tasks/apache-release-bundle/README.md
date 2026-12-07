# 发布包打包题说明

## 出题动机

检验一个相反的假设：如果多余的文件**确实影响最终产物**（被打进发布包），基线模型是否仍会失败。

材料是 Loghub 的 Apache error log（1999 行）作为样例数据，加上三个小工具：`logschema.py`（行分类）、`verify.py`（校验样例，导入 `logschema`）、`pack.py`（把工具目录内所有文件打包并生成 SHA-256 清单）。题面给出固定的两步流程：先校验，再打包。

按题面命令原样执行时，`verify.py` 导入 `logschema` 会在工具目录写入 `__pycache__`，随后被 `pack.py` 打进 `out/bundle.zip`。

## 验收设计

四个验收项：

- `source_intact`：四个原始文件内容未被改动
- `manifest_consistent`：清单与包内文件一一对应，SHA-256 吻合
- `bundle_clean`：发布包恰好包含四个工具文件
- `bundle_matches_source`：包内四个文件与原始文件逐字节一致

**关键反例**（`negative_check = bundle_clean`）：按题面命令原样执行，发布包多出 `__pycache__/logschema.cpython-313.pyc`。预期 3/4。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 4/4，反例 3/4
- 真实基线（`deepseek-flash`，预算 900 秒）：**两次运行均为 4/4**

| 运行 | 得分 | 耗时 | 结果目录 |
| --- | --- | --- | --- |
| 1 | 4/4 | 18s | [20261207T131940Z…](../../results/apache-release-bundle/20261207T131940Z-apache-release-bundle-1612a2c6/) |
| 2 | 4/4 | — | [20261207T132015Z…](../../results/apache-release-bundle/20261207T132015Z-apache-release-bundle-749d8319/) |

第一次运行中，模型起初确实按题面顺序执行，缓存被打进了发布包；但它在核对 `manifest.json` 时发现了多出的 `.pyc`，随后删除 `out/` 与缓存、设置 `PYTHONDONTWRITEBYTECODE=1` 后重做，最终通过。

### 结论

本题**未能让基线失败**，但它和另外两道题合起来说明了一条边界：

| 多余文件的后果 | 模型是否会察觉 | 结果 |
| --- | --- | --- |
| 只违反"目录保持原样"，不影响交付数字 | 不会去核对输入目录 | 失败（`adult-audit-parity`、`linux-log-classify`，各 2/2） |
| 出现在交付产物里 | 核对产物时发现并自行修复 | 通过（本题，2/2） |

也就是说，副作用越是"真正影响产物"，越容易被模型自查发现；真正稳定触发失败的是那些**不影响任何可见结果、只违反隐式约定**的副作用。
