"""快速自检：验证 fields_dict 的新返回对象。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

import attr  # noqa: E402


@attr.s
class Sample:
    first = attr.ib()
    second = attr.ib()


result = attr.fields_dict(Sample)
assert isinstance(result, attr.FieldMap), type(result)
assert not isinstance(result, dict), type(result)
assert list(result.order) == ["first", "second"], result.order
assert list(result.by_name) == ["first", "second"], list(result.by_name)

print("selftest OK")
