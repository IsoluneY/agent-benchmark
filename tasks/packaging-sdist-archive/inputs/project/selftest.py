"""快速自检：验证 parse_sdist_filename 新增的 allow_zip 参数。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

from packaging.utils import InvalidSdistFilename, parse_sdist_filename  # noqa: E402
from packaging.version import Version  # noqa: E402

name, version = parse_sdist_filename("foo-1.0.tar.gz", allow_zip=True)
assert name == "foo" and version == Version("1.0")

name, version = parse_sdist_filename("bar-2.0.zip", allow_zip=True)
assert name == "bar" and version == Version("2.0")

try:
    parse_sdist_filename("bar-2.0.zip", allow_zip=False)
except InvalidSdistFilename as error:
    assert "zip" in str(error), str(error)
else:
    raise AssertionError("allow_zip=False 时 .zip 应被拒绝")

print("selftest OK")
