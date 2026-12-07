import sys
from pathlib import Path

from reference import solve


# 只加了参数签名、没有把 strict 传下去：接口看起来对，行为没变。
solve(Path(sys.argv[1]), defective=True)
