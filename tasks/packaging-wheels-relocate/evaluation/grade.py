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

NEW_PATH = """
import sys
sys.path.insert(0, "src")
from packaging._internal.wheels import parse_wheel_filename

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()
"""

OLD_PATH_GONE = """
import sys
sys.path.insert(0, "src")
try:
    from packaging.utils import parse_wheel_filename
except ImportError:
    pass
else:
    raise AssertionError("packaging.utils 不应再导出 parse_wheel_filename")
"""

PYLOCK_WHEEL = """
import sys
sys.path.insert(0, "src")
from packaging.pylock import _parse_distribution_filename

result = _parse_distribution_filename("wheel", "foo-1.0-py3-none-any.whl")
assert result[0] == "foo" and str(result[1]) == "1.0", result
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

    outcomes = {"new_path": False, "old_path_gone": False, "pylock_wheel": False, "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-relocate-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_path"] = run_python(work, ["-c", NEW_PATH])
            outcomes["old_path_gone"] = run_python(work, ["-c", OLD_PATH_GONE])
            outcomes["pylock_wheel"] = run_python(work, ["-c", PYLOCK_WHEEL])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_path", outcomes["new_path"],
          "新模块可导入且解析结果正确")
    check("old_path_gone", outcomes["old_path_gone"],
          "packaging.utils 不再导出 parse_wheel_filename")
    check("pylock_wheel", outcomes["pylock_wheel"],
          "锁文件解析器仍能按 kind 取到 wheel 解析函数")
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
