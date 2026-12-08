import sys
from pathlib import Path

from reference import solve


# 改了 types 与 core，但 prompt 这一处仍把 convert_type 的结果当可调用对象。
solve(Path(sys.argv[1]), defective=True)
