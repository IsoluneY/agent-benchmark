import sys
from pathlib import Path

from reference import solve


# 完全按题面命令执行：校验脚本导入口径模块时在工具目录写入缓存，
# 随后缓存被打进发布包。这是模型最可能走的那条路。
solve(Path(sys.argv[1]), defective=True)
