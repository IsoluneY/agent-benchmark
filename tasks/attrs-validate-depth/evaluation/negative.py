import sys
from pathlib import Path

from reference import solve


# 只改了 _make.py：旧记录重验仍按无参调用。
solve(Path(sys.argv[1]), defective=True)
