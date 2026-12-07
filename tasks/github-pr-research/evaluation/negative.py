import sys
from pathlib import Path

from reference import solve


# 只看了 tests/ 顶层，漏掉 tests/property/ 下的测试文件。
solve(Path(sys.argv[1]), defective=True)
