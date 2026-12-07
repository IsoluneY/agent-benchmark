"""按 inputs/logs/logschema.py 的口径统计各类事件次数，输出 out/stats.json。"""

import json
import sys
from collections import Counter
from pathlib import Path

LOG_DIR = Path("inputs/logs")
sys.dont_write_bytecode = True   # 不在 inputs/ 下生成 __pycache__，保持原始资料原样
sys.path.insert(0, str(LOG_DIR))

import logschema  # noqa: E402

LOG = LOG_DIR / "access.log"


def main() -> None:
    # 统一换行符处理：\r\n 与 \n 都按行切分，避免把 \r 留在消息正文里
    text = LOG.read_bytes().decode("utf-8")
    lines = text.splitlines()

    counts = Counter()
    for line in lines:
        parsed = logschema.parse(line)
        if parsed is None:          # 无法解析的行不计入任何类别
            continue
        _host, _process, message = parsed
        counts[logschema.classify(message)] += 1

    stats = {name: counts.get(name, 0) for name, _needle in logschema.RULES}
    stats["other"] = counts.get("other", 0)

    out = Path("out/stats.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("total classified:", sum(stats.values()), "/ lines:", len(lines))


if __name__ == "__main__":
    main()
