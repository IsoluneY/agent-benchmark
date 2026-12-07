import sys
from pathlib import Path

from reference import solve


# 对测试集做了"去点"的规范化，违反了字节级精确口径。
solve(Path(sys.argv[1]), defective=True)
