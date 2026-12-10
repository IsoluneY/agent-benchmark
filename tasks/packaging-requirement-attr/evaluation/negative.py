import sys
from pathlib import Path

from reference import solve


# 只改了对外属性：内部读取器仍按旧属性名访问。
solve(Path(sys.argv[1]), defective=True)
