import sys
from pathlib import Path

from reference import solve


# 只移动了实现：pylock 仍从 utils 取解析函数。
solve(Path(sys.argv[1]), defective=True)
