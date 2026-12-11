import sys
from pathlib import Path

from reference import solve


# 只改了 utils.py：旧的导入器仍按 InvalidWheelFilename 捕获。
solve(Path(sys.argv[1]), defective=True)
