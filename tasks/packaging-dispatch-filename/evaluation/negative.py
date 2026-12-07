import sys
from pathlib import Path

from reference import solve


# 只改了 utils.py：新接口正确、自测脚本也能跑通，
# 但 pylock.py 里通过动态查找使用旧四元组的两处调用会在运行时出错。
solve(Path(sys.argv[1]), defective=True)
