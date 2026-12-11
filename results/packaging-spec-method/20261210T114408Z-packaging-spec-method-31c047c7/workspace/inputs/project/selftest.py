"""快速自检：验证 SpecifierSet 的新方法名。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.specifiers import SpecifierSet  # noqa: E402

assert SpecifierSet(">=1.0").matches("1.5") is True
assert SpecifierSet("<1.0").matches("2.0") is False

print("selftest OK")
