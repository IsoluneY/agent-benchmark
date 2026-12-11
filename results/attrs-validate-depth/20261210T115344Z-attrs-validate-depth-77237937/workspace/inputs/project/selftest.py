"""快速自检：验证 validate 新增的 deep 参数。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import sys

sys.path.insert(0, "src")

import attr  # noqa: E402
import attrs  # noqa: E402


@attrs.define
class Inner:
    value: int = attrs.field(validator=attrs.validators.instance_of(int))


@attrs.define
class Outer:
    inner: Inner


attr.set_run_validators(False)
outer = Outer(Inner("bad"))
attr.set_run_validators(True)

attrs.validate(outer, deep=False)

try:
    attrs.validate(outer, deep=True)
except TypeError:
    pass
else:
    raise AssertionError("deep=True 时嵌套对象的验证器应当被执行")

print("selftest OK")
