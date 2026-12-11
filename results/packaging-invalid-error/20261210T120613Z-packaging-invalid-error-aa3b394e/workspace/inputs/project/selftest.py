"""快速自检：验证 parse_wheel_filename 抛出的新异常类型。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.utils import (  # noqa: E402
    InvalidWheelFilename,
    WheelFilenameError,
    parse_wheel_filename,
)

try:
    parse_wheel_filename("not-a-wheel.txt")
except WheelFilenameError as error:
    assert not isinstance(error, InvalidWheelFilename), type(error)
else:
    raise AssertionError("非法扩展名应当抛 WheelFilenameError")

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()

print("selftest OK")
