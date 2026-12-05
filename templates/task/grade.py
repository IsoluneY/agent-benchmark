import json
import sys
from pathlib import Path


def grade(workspace):
    # Return check dictionaries with keys id, passed and detail.
    raise NotImplementedError(f"独立检查 {workspace} 中的交付物。")


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except NotImplementedError as error:
        print(error, file=sys.stderr)
        sys.exit(2)
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
