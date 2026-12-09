import sys
from pathlib import Path

from reference import solve


# 参考解改一处：把不兼容变更放进了 Added。
solve(Path(sys.argv[1]), breaking_to_added=True)
