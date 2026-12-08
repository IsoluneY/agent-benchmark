"""快速自检：验证 tags.parse_tag 的新返回对象。

这个脚本只覆盖本次改动涉及的接口（tags.py 里的新返回对象），不涉及项目里
其他模块；它跑通只说明新接口可用，不代替项目完整的测试。
"""

import sys
from dataclasses import is_dataclass

sys.path.insert(0, "src")

from packaging.tags import (  # noqa: E402
    InvalidTag,
    Tag,
    TooManyTagsError,
    UnsortedTagsError,
    parse_tag,
)

parsed = parse_tag("py3-none-any")
assert is_dataclass(parsed), type(parsed)
assert parsed.tags == frozenset({Tag("py3", "none", "any")}), parsed.tags
assert isinstance(parsed.tags, frozenset), type(parsed.tags)
assert parsed.compressed == "py3-none-any", parsed.compressed

many = parse_tag("py2.py3-none-any")
assert len(many.tags) == 2, many.tags
assert many.compressed == "py2.py3-none-any", many.compressed

with_limit = parse_tag("py2.py3-none-any", limit=2)
assert len(with_limit.tags) == 2, with_limit.tags
try:
    parse_tag("py2.py3-none-any", limit=1)
except TooManyTagsError:
    pass
else:
    raise AssertionError("超过 limit 时应抛出 TooManyTagsError")

try:
    parse_tag("py3.py2-none-any", validate_order=True)
except UnsortedTagsError:
    pass
else:
    raise AssertionError("未排序的压缩标签集应抛出 UnsortedTagsError")

try:
    parse_tag("nope")
except InvalidTag:
    pass
else:
    raise AssertionError("非法标签应抛出 InvalidTag")

print("selftest OK")
