import sys
from pathlib import Path

from reference import solve


# 只改了 utils.py：锁文件解析与归档索引仍按无参调用。
solve(Path(sys.argv[1]), defective=True)
