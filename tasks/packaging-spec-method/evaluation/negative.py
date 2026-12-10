import sys
from pathlib import Path

from reference import solve


# 只改了方法名：内部读取器仍按旧方法调用。
solve(Path(sys.argv[1]), defective=True)
