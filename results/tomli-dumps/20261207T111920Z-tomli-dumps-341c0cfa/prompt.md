# 为 TOML 解析器补上序列化能力

团队的工具链在生成配置文件时需要把内存里的字典写成 TOML。目前项目里只 vendored 了解析器（`tomli`），只能读不能写，每次都要手拼字符串，很容易漏转义。

希望补一个最小可用的序列化函数，要求**往返一致**：解析 → 序列化 → 再解析，得到的字典必须与第一次解析的结果相等。

## 可用资料

- `inputs/project/src/tomli/`：真实解析器源码（938 行，入口 `loads` / `load`）
- `inputs/project/tests/`：现有 16 个测试，**请勿修改**
- `inputs/project/fixtures/`：28 个真实 TOML 文件（覆盖字符串转义、数组、内联表、日期时间等）
- `inputs/project/LICENSE`：上游许可（MIT）

## 需求

1. 新增 `tomli.dumps(obj: dict) -> str`，并在 `tomli/__init__.py` 的 `__all__` 中导出。
2. 对 `fixtures/` 下的每个文件，`loads(dumps(loads(text))) == loads(text)` 必须成立。
3. 序列化结果必须是**合法 TOML**：能被本项目的 `loads` 重新解析。
4. 不得修改现有解析行为：`tests/` 下 16 个用例必须继续通过。
5. 不得引入第三方依赖。

## 提示

- 字典中的子表既可以写成内联表 `{...}`，也可以写成 `[table]` 段；`fixtures/` 里有嵌套结构，两种都要能处理。
- 值是列表且元素都是字典时，属于"数组表"，需要用 `[[table]]` 语法。
- 字符串里的引号、反斜杠、换行必须正确转义。
- 日期时间对象要写成 TOML 的日期时间字面量。

## 交付

- 修改后的 `inputs/project/src/tomli/`（可以新增文件）
- 不要修改 `inputs/project/tests/` 与 `inputs/project/fixtures/`

## 环境

Python 3.12+，标准库即可。测试运行方式：

```sh
cd inputs/project
PYTHONPATH=src python -m unittest tests.test_error tests.test_misc
```
