import sys
from pathlib import Path

from reference import solve


# 统计数字全对，但加载口径模块时在 inputs/logs/ 留下了 __pycache__。
solve(Path(sys.argv[1]), defective=True)
