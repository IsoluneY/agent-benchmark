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

NEW_ERROR = """
import sys
sys.path.insert(0, "src")
from packaging.utils import InvalidWheelFilename, WheelFilenameError, parse_wheel_filename

for bad in ("not-a-wheel.txt", "foo-1.0-py3-none-any.zip"):
    try:
        parse_wheel_filename(bad)
    except WheelFilenameError as error:
        assert not isinstance(error, InvalidWheelFilename), type(error)
    else:
        raise AssertionError(bad)
"""

OLD_HANDLER = """
import sys
sys.path.insert(0, "src")
from packaging._internal.legacy._handler import probe

assert probe("not-a-wheel.txt") == "skipped", probe("not-a-wheel.txt")
assert probe("foo-1.0-py3-none-any.whl") == "ok"
"""

NORMAL = """
import sys
sys.path.insert(0, "src")
from packaging.tags import Tag
from packaging.utils import parse_wheel_filename

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()
assert tags == frozenset({Tag("py3", "none", "any")}), tags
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

    outcomes = {"new_error": False, "old_handler": False, "normal": False, "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-invalid-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_error"] = run_python(work, ["-c", NEW_ERROR])
            outcomes["old_handler"] = run_python(work, ["-c", OLD_HANDLER])
            outcomes["normal"] = run_python(work, ["-c", NORMAL])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_error", outcomes["new_error"],
          "非法文件名抛 WheelFilenameError，且不再是 InvalidWheelFilename")
    check("old_handler", outcomes["old_handler"],
          "旧的导入器仍能把不可解析的文件名识别为 skipped")
    check("normal_paths", outcomes["normal"], "合法文件名的解析结果不变")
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
