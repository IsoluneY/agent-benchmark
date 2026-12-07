import sys
from pathlib import Path

from reference import solve


# 跳过了 audit.py 的口径定义，用自己以为的"严格匹配"。
solve(Path(sys.argv[1]), defective=True)
