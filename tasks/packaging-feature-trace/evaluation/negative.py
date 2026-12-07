import sys
from pathlib import Path

from reference import solve


# 第 1 条把模块写成使用方 pylock.py，其余全对。
solve(Path(sys.argv[1]), defective=True)
