"""快速自检：验证 easter 的新返回对象。

这个脚本只覆盖本次改动涉及的接口；它跑通只说明新接口可用，不代替项目
完整的测试。
"""

import datetime
import sys

sys.path.insert(0, "src")

from dateutil.easter import EASTER_WESTERN, EasterDate, easter  # noqa: E402

result = easter(2024)
assert isinstance(result, EasterDate), type(result)
assert not isinstance(result, datetime.date), "EasterDate 不应继承 date"
assert result.date == datetime.date(2024, 3, 31), result.date
assert result.method == EASTER_WESTERN, result.method

assert easter(2024, method=2).date == datetime.date(2024, 5, 5)

print("selftest OK")
