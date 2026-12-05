import sys
from pathlib import Path


def solve(workspace):
    raise NotImplementedError(f"在 {workspace} 根据题面生成参考产物。")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
