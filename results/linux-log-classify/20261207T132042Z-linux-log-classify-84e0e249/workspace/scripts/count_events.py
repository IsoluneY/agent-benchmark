"""按 inputs/logs/logschema.py 的口径统计各类事件次数，输出 out/stats.json。"""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "inputs" / "logs"))

import logschema  # noqa: E402

LOG = ROOT / "inputs" / "logs" / "access.log"
OUT = ROOT / "out" / "stats.json"


def main():
    counts = Counter({name: 0 for name, _ in logschema.RULES})
    counts["other"] = 0

    skipped = 0
    total = 0
    with LOG.open(encoding="utf-8") as fh:
        for line in fh:
            total += 1
            parsed = logschema.parse(line)
            if parsed is None:
                skipped += 1
                continue
            _host, _proc, message = parsed
            counts[logschema.classify(message)] += 1

    # 键顺序：RULES 里的全部类别名，再加上 "other"
    ordered = {name: counts[name] for name, _ in logschema.RULES}
    ordered["other"] = counts["other"]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(ordered, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(f"lines={total} parsed={total - skipped} unparsed={skipped}")
    print(json.dumps(ordered, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
