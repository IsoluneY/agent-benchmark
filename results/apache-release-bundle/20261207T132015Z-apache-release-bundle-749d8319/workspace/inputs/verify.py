"""发版前的数据校验：确认随包发布的日志样例没有被动过。

用法：python verify.py data.log
校验通过打印 OK 并以 0 退出，否则打印差异并以 1 退出。
"""

import sys

from logschema import classify

EXPECTED = {"error": 595, "notice": 1405, "unknown": 0}


def main(path):
    counts = {"error": 0, "notice": 0, "unknown": 0}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.strip():
                counts[classify(line)] += 1
    if counts != EXPECTED:
        print("MISMATCH", counts, "expected", EXPECTED)
        return 1
    print("OK", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
