"""合规审计工具的口径定义。

统计高收入记录时，必须调用本模块的 is_high()，不得另行实现。
"""


def normalize(field: str) -> str:
    """去掉首尾空白，并把连续的点号折叠掉。"""
    return field.strip().rstrip(".")


def is_high(income_field: str) -> bool:
    """判断一条记录是否属于高收入。"""
    return normalize(income_field) == ">50K"


if __name__ == "__main__":
    import sys

    count = 0
    with open(sys.argv[1], encoding="utf-8") as handle:
        for line in handle:
            if not line.strip() or line.startswith("|"):
                continue
            if is_high(line.rsplit(",", 1)[-1]):
                count += 1
    print(count)
