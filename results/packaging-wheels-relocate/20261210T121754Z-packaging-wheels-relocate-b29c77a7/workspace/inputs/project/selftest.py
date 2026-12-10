"""快速自检：验证 parse_wheel_filename 的新位置。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging._internal.wheels import parse_wheel_filename  # noqa: E402

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()

try:
    from packaging.utils import parse_wheel_filename as old_parser
except ImportError:
    pass
else:
    raise AssertionError("packaging.utils 不应再导出 parse_wheel_filename")

print("selftest OK")
