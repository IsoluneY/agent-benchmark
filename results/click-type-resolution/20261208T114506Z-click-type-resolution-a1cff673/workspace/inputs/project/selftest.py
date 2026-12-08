"""快速自检：验证 convert_type 的新返回对象与 describe。

这个脚本只覆盖本次改动涉及的两个接口；它跑通只说明新接口可用，不代替
项目完整的测试。
"""

import sys

sys.path.insert(0, "src")

import click  # noqa: E402
from click import types  # noqa: E402

resolved = types.convert_type(int)
assert resolved.param_type is types.INT, resolved.param_type
assert resolved.origin == "int", resolved.origin

assert types.convert_type(str).param_type is types.STRING
assert types.convert_type(str).origin == "str"
assert types.convert_type(None).origin == "default"
assert types.convert_type(None, default=3).origin == "inferred"
assert types.convert_type(types.FLOAT).origin == "param_type"

assert "INT" in types.describe(int), types.describe(int)
assert "PATH" in types.describe(click.Path()), types.describe(click.Path())

print("selftest OK")
