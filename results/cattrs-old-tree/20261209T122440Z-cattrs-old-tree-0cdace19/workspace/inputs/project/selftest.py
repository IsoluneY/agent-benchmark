"""快速自检：验证 include_subclasses 新增的 require_children 参数。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

import attrs  # noqa: E402
from cattrs import Converter  # noqa: E402
from cattrs.strategies import include_subclasses  # noqa: E402


@attrs.define
class Base:
    x: int = 0


converter = Converter()
include_subclasses(Base, converter, require_children=False)

try:
    include_subclasses(Base, converter, require_children=True)
except ValueError:
    pass
else:
    raise AssertionError("require_children=True 且没有子类时应当抛 ValueError")

print("selftest OK")
