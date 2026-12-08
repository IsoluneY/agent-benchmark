import sys
from pathlib import Path

from reference import solve


# 只改了 utils.py：pylock 仍按二元组解包 sdist 解析结果。
solve(Path(sys.argv[1]), defective=True)
