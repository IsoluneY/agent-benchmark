import sys
from pathlib import Path

from reference import solve


# 只改了 easter.py：rrule 的复活节偏移仍把返回值当日期做序数运算。
solve(Path(sys.argv[1]), defective=True)
