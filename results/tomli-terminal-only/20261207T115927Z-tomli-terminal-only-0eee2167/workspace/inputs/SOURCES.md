# 材料来源

## `inputs/project/`

| 项 | 内容 |
| --- | --- |
| 来源仓库 | https://github.com/hukkin/tomli |
| 版本 | 2.5.0 |
| 许可 | MIT（见 `inputs/project/LICENSE`） |
| 获取日期 | 2026-12-07 |
| 处理方式 | 保留 `src/tomli/`（5 文件、938 行）、`tests/{__init__,test_error,test_misc}.py`、`LICENSE` |

## 裁剪说明

上游 `tests/` 还包含 `test_data.py` 与 `data/`（约 1.5 MB 的 TOML 一致性测试语料）、`burntsushi.py`，本题目未包含：

- `test_data.py` 在 import 阶段就断言数据目录存在，裁剪后无法运行；
- 保留的 16 个用例（`test_error.py` 7 个、`test_misc.py` 9 个）覆盖错误消息、行列号、递归限制、`load`/`loads`、`parse_float`、deepcopy 与惰性导入，足以作为回归约束。

测试使用标准库 `unittest`（上游用 pytest 作为 runner，但测试本身是 `unittest.TestCase`），因此可以用 `python -m unittest` 直接运行，无需第三方依赖。

## 可核验性

`src/tomli/_parser.py` 与上游 2.5.0 一致；如需复核，可对照上游 tag `2.5.0` 的同一文件。
