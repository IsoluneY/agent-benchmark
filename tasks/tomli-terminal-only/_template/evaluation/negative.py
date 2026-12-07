import sys
from pathlib import Path


def create_near_miss(workspace):
    raise NotImplementedError(f"在 {workspace} 生成违反一项关键规则的结果。")


if __name__ == "__main__":
    create_near_miss(Path(sys.argv[1]))
