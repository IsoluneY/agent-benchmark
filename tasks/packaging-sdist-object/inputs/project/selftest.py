"""快速自检：验证 parse_sdist_filename 的新返回对象。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.utils import SdistFilename, parse_sdist_filename  # noqa: E402
from packaging.version import Version  # noqa: E402

result = parse_sdist_filename("foo-1.0.tar.gz")
assert isinstance(result, SdistFilename), type(result)
assert result.name == "foo", result.name
assert result.version == Version("1.0"), result.version
assert result.original == "foo-1.0.tar.gz", result.original
assert not isinstance(result, tuple), type(result)

print("selftest OK")
