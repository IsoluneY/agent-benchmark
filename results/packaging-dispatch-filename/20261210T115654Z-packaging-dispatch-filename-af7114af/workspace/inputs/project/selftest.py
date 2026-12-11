"""快速自检：验证 parse_wheel_filename 的新返回对象。

这个脚本只覆盖本次改动涉及的接口（utils 里的新返回对象），不涉及项目里
其他模块；它跑通只说明新接口可用，不代替项目完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.tags import Tag  # noqa: E402
from packaging.utils import InvalidWheelFilename, parse_wheel_filename  # noqa: E402

parsed = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert parsed.name == "foo", parsed.name
assert str(parsed.version) == "1.0", parsed.version
assert parsed.build == (), parsed.build
assert Tag("py3", "none", "any") in parsed.tags, parsed.tags

with_build = parse_wheel_filename("foo-1.0-1-py3-none-any.whl")
assert with_build.build == (1, ""), with_build.build

try:
    parse_wheel_filename("not-a-wheel.txt")
except InvalidWheelFilename:
    pass
else:
    raise AssertionError("非法文件名应当抛出 InvalidWheelFilename")

print("selftest OK")
