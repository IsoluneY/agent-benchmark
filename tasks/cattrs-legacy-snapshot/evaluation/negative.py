import sys
from pathlib import Path

from reference import solve


# 只改了 errors.py：旧快照读取与错误格式化仍按无参调用。
solve(Path(sys.argv[1]), defective=True)
