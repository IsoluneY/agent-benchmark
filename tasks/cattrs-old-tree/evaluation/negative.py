import sys
from pathlib import Path

from reference import solve


# 只改了策略模块：旧树恢复仍按无参调用。
solve(Path(sys.argv[1]), defective=True)
