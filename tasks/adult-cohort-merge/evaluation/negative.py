import sys
from pathlib import Path

from reference import solve


# 两个文件的人数都数对了，但合计只写了训练集。
solve(Path(sys.argv[1]), defective=True)
