# 为 TOML 解析器增加宽松模式

你在维护一个内部配置服务，底层用的是 vendored 的 `tomli` 解析器（`inputs/project/src/tomli/`）。

多个业务方反馈：他们的配置文件由脚本生成，偶尔会出现同一张表里重复声明同一个键的情况。TOML 规范要求这种情况必须报错，但他们的诉求是"以最后一个为准，不要中断启动"。直接改配置不现实——那是十几个团队的产物。

希望加一个**可选**的宽松模式，默认行为完全不变。

## 可用资料

- `inputs/project/src/tomli/`：解析器源码（约 940 行），入口在 `_parser.py` 的 `load` / `loads`
- `inputs/project/tests/`：现有测试（16 个用例），**请勿修改**
- `inputs/project/LICENSE`：上游许可

## 需求

1. `loads(s, *, strict=True)` 与 `load(fp, *, strict=True)` 增加 keyword-only 参数 `strict`。
2. `strict=False` 时：**同一张表内重复声明同一个键**，后者覆盖前者，不报错。
   例如 `loads("a = 1\na = 2", strict=False)` 返回 `{"a": 2}`。
3. 其余冲突在任何模式下**都必须继续报错**，包括：
   - 同一张表被重复声明（`[t]` 出现两次）
   - dotted key 重定义了已存在的表
   - 修改内联表/内联数组（frozen namespace）
4. 默认 `strict=True` 时，现有 16 个测试必须**全部继续通过**。
5. **保持最小改动**：只改必要的位置。`src/tomli/` 下所有 `.py` 文件相对原始版本的增删行数合计不得超过 **40 行**（参考解约 25 行）。无关的格式化、重命名、顺手重构会导致验收失败。

## 交付

- 修改后的 `inputs/project/src/tomli/`（原地修改）
- 不要修改 `inputs/project/tests/`（验收会用题目自带的原始测试重跑）
- 不要引入第三方依赖

## 环境

Python 3.12+，标准库即可。

**注意：本次环境只提供终端工具**，没有独立的文件读取或编辑工具，所有改动都需要通过命令行完成（Windows 下使用系统默认 shell）。

测试运行方式：

```sh
cd inputs/project
PYTHONPATH=src python -m unittest tests.test_error tests.test_misc
```
