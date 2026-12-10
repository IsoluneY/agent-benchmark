"""快速自检：验证 canonicalize_name 的新默认值。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.utils import InvalidName, canonicalize_name  # noqa: E402

assert canonicalize_name("Foo_Bar") == "foo-bar"

try:
    canonicalize_name("foo bar")
except InvalidName:
    pass
else:
    raise AssertionError("默认应校验名称")

print("selftest OK")
