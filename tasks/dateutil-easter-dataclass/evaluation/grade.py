"""评分器。隐藏检查只存在于本文件，不进入模型的工作区。"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ENV_KEYS = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
            "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "PYTHONIOENCODING"}

NEW_API = """
import datetime, sys
sys.path.insert(0, "src")
from dateutil.easter import EASTER_ORTHODOX, EASTER_WESTERN, EasterDate, easter

result = easter(2024)
assert isinstance(result, EasterDate), type(result)
assert not isinstance(result, datetime.date), "EasterDate 不应继承 date"
assert result.date == datetime.date(2024, 3, 31), result.date
assert result.method == EASTER_WESTERN, result.method
assert easter(2024, EASTER_ORTHODOX).date == datetime.date(2024, 5, 5)
"""

BYEASTER = """
import datetime, sys
sys.path.insert(0, "src")
from dateutil.rrule import YEARLY, rrule

dates = [d.date() for d in rrule(YEARLY, dtstart=datetime.datetime(2024, 1, 1),
                                 count=2, byeaster=0)]
assert dates == [datetime.date(2024, 3, 31), datetime.date(2025, 4, 20)], dates

offset = [d.date() for d in rrule(YEARLY, dtstart=datetime.datetime(2024, 1, 1),
                                  count=1, byeaster=1)]
assert offset == [datetime.date(2024, 4, 1)], offset
"""

OTHERS = """
import datetime, sys
sys.path.insert(0, "src")
from dateutil.rrule import MONTHLY, YEARLY, rrule

yearly = [d.date() for d in rrule(YEARLY, dtstart=datetime.datetime(2024, 1, 1), count=2)]
assert yearly == [datetime.date(2024, 1, 1), datetime.date(2025, 1, 1)], yearly
monthly = [d.date() for d in rrule(MONTHLY, dtstart=datetime.datetime(2024, 1, 15), count=2)]
assert monthly == [datetime.date(2024, 1, 15), datetime.date(2024, 2, 15)], monthly
"""

SELFTEST = """
import subprocess, sys
raise SystemExit(subprocess.run([sys.executable, "-B", "selftest.py"]).returncode)
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def child_env():
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_KEYS}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_python(work, args):
    try:
        proc = subprocess.run([sys.executable, "-B", *args], cwd=work, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60,
                              env=child_env(), check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    project = workspace / "inputs" / "project"
    baseline = original_inputs / "project"

    current = project / "selftest.py"
    original = baseline / "selftest.py"
    intact = current.is_file() and original.is_file() and digest(current) == digest(original)
    check("selftest_untouched", intact, "selftest.py 与原始版本一致")

    outcomes = {"new_api": False, "byeaster": False, "others": False, "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-easter-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run_python(work, ["-c", NEW_API])
            outcomes["byeaster"] = run_python(work, ["-c", BYEASTER])
            outcomes["others"] = run_python(work, ["-c", OTHERS])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"],
          "easter 返回 EasterDate，date 与 method 取值正确")
    check("byeaster_rrule", outcomes["byeaster"],
          "按复活节偏移生成的重复规则日期不变")
    check("other_freqs", outcomes["others"], "其他频率的重复规则日期不变")
    check("selftest_passes", outcomes["selftest"], "项目自带的 selftest.py 运行通过")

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
