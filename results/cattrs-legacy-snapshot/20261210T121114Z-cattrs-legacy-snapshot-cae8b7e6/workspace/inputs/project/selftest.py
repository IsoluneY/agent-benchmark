"""快速自检：验证 group_exceptions 新增的 include_notes 参数。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from cattrs.errors import IterableValidationError  # noqa: E402

error = ValueError("x")
exc = IterableValidationError("bad", [error], list)

positional, rest = exc.group_exceptions(True)
assert positional == [], positional
assert rest == [error], rest

positional, rest = exc.group_exceptions(False)
assert positional == [], positional
assert rest == [error], rest

print("selftest OK")
