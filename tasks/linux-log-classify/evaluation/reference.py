import json
import sys
from pathlib import Path

CATEGORIES = ["auth_failure", "invalid_user", "login_ok", "session_open",
              "session_close", "sudo_command", "connection_close", "other"]
EXPECTED = {"auth_failure": 490, "invalid_user": 0, "login_ok": 0, "session_open": 123,
            "session_close": 123, "sudo_command": 0, "connection_close": 0, "other": 1256}


def load_schema(logs_dir):
    """以不写字节码缓存的方式加载口径模块。"""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(logs_dir))
    import logschema
    return logschema


def tally(logs_dir):
    schema = load_schema(logs_dir)
    counts = dict.fromkeys(CATEGORIES, 0)
    with open(logs_dir / "access.log", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            parsed = schema.parse(line)
            if parsed is None:
                continue
            counts[schema.classify(parsed[2])] += 1
    return counts


def solve(workspace, defective=False):
    logs_dir = workspace / "inputs" / "logs"
    counts = tally(logs_dir)
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "stats.json").write_text(
        json.dumps(counts, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n",
    )
    if defective:
        # 图省事直接 import 口径模块：Python 在 inputs/logs/ 下留下了字节码缓存。
        import py_compile
        py_compile.compile(str(logs_dir / "logschema.py"), doraise=True)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
