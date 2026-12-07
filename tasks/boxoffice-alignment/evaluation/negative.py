import sys
from pathlib import Path

from reference import solve


# 退化成"忽略大小写的字符串相等"，只对上 3 部，其余 7 部被当成不同电影。
solve(Path(sys.argv[1]), defective=True)
