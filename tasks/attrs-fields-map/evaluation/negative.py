import sys
from pathlib import Path

from reference import solve


# 只改了 _make.py 与导出：旧布局记录仍把返回值当字典迭代。
solve(Path(sys.argv[1]), defective=True)
