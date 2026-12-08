import sys
from pathlib import Path

from reference import solve


# 只改了两个描述函数，没有同步 str(token) 与语法错误信息中的使用点。
solve(Path(sys.argv[1]), defective=True)
