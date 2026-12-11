"""快速自检：验证 Requirement 的新属性名。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.requirements import Requirement  # noqa: E402

req = Requirement("foo>=1.0")
assert req.project_name == "foo", req.project_name
assert str(req) == "foo>=1.0", str(req)

print("selftest OK")
