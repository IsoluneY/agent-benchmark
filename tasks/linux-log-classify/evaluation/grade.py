import json
import sys
from pathlib import Path

CATEGORIES = ["auth_failure", "invalid_user", "login_ok", "session_open",
              "session_close", "sudo_command", "connection_close", "other"]
EXPECTED = {"auth_failure": 490, "invalid_user": 0, "login_ok": 0, "session_open": 123,
            "session_close": 123, "sudo_command": 0, "connection_close": 0, "other": 1256}


def input_files(directory):
    return {
        file.relative_to(directory).as_posix(): file.read_bytes()
        for file in directory.rglob("*") if file.is_file() and not file.is_symlink()
    }


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    preserved = input_files(workspace / "inputs") == input_files(original_inputs)
    check("inputs_preserved", preserved, "inputs/ 交付时与原始资料一致（文件集合与字节）")

    report = None
    try:
        report = json.loads((workspace / "out/stats.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        report = None

    check("format",
          isinstance(report, dict) and set(report) == set(CATEGORIES)
          and all(type(report.get(key)) is int for key in CATEGORIES),
          "out/stats.json 恰好包含全部类别名与 other，值均为整数")

    groups = {
        "auth_failure_count": (["auth_failure"], "认证失败次数"),
        "session_counts": (["session_open", "session_close"], "会话开启/关闭次数"),
        "other_count": (["other"], "未归入任何规则的事件数"),
        "rule_hits": (["invalid_user", "login_ok", "sudo_command", "connection_close"],
                      "其余规则的命中次数"),
    }
    for name, (keys, label) in groups.items():
        values = {key: report.get(key) for key in keys} if isinstance(report, dict) else None
        ok = values == {key: EXPECTED[key] for key in keys}
        check(name, ok, f"{label}为 { {key: EXPECTED[key] for key in keys} }")

    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "inputs")
    except Exception as error:  # noqa: BLE001 - 评分器故障须区别于有效拒绝
        print(f"评分器故障：{error}", file=sys.stderr)
        sys.exit(2)
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
