import sys
from pathlib import Path

from reference import solve


# 只改了默认值：旧报表读取器仍按默认调用。
solve(Path(sys.argv[1]), defective=True)
