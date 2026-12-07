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
import sys
sys.path.insert(0, "src")
from packaging import utils
from packaging.tags import Tag
from packaging.utils import InvalidWheelFilename, parse_wheel_filename

assert "WheelFilename" in utils.__all__
parsed = parse_wheel_filename("some_project-2.3.1-7.ab-py3-none-any.whl")
assert parsed.name == "some-project"
assert str(parsed.version) == "2.3.1"
assert parsed.build == (7, ".ab")
assert Tag("py3", "none", "any") in parsed.tags
for bad in ("not-a-wheel.txt", "foo-1.0-py3-none-any.zip", "foo-xxx-1-py3-none-any.whl"):
    try:
        parse_wheel_filename(bad)
    except InvalidWheelFilename:
        continue
    raise AssertionError("应拒绝: " + bad)
try:
    parse_wheel_filename("foo-1.0-py3.py2-none-any.whl", validate_order=True)
except InvalidWheelFilename:
    pass
else:
    raise AssertionError("validate_order 应拒绝未排序的标签")
"""

SELFTEST = """
import subprocess, sys
raise SystemExit(subprocess.run([sys.executable, "-B", "selftest.py"]).returncode)
"""

PYLOCK = """
import sys
sys.path.insert(0, "src")
from packaging.pylock import Pylock, PylockValidationError
from packaging.tags import Tag

def lock(package_name, filename):
    return {"lock-version": "1.0", "created-by": "grade", "packages": [
        {"name": package_name, "version": "1.0", "wheels": [{"path": filename, "filename": filename, "hashes": {"sha256": "0" * 64}}]}]}

good = lock("foo", "foo-1.0-py3-none-any.whl")
parsed = Pylock.from_dict(good)
chosen = list(parsed.select(tags=[Tag("py3", "none", "any")]))
assert len(chosen) == 1, chosen
assert chosen[0][1].filename == "foo-1.0-py3-none-any.whl"

bad = lock("bar", "foo-1.0-py3-none-any.whl")
try:
    Pylock.from_dict(bad)
except PylockValidationError:
    pass
else:
    raise AssertionError("包名与 wheel 文件名不一致时应当校验失败")

broken = lock("foo", "foo-1.0.whl")
try:
    Pylock.from_dict(broken)
except PylockValidationError:
    pass
else:
    raise AssertionError("非法 wheel 文件名应当校验失败")
"""

SDIST = """
import sys
sys.path.insert(0, "src")
from packaging.utils import parse_sdist_filename
name, version = parse_sdist_filename("foo-1.0.tar.gz")
assert name == "foo" and str(version) == "1.0"
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(work, code):
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_KEYS}
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run([sys.executable, "-B", "-c", code], cwd=work, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60,
                              env=env, check=False)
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

    outcomes = {"new_api": False, "selftest": False, "pylock": False, "sdist": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-wheel-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run(work, NEW_API)
            outcomes["selftest"] = run(work, SELFTEST)
            outcomes["pylock"] = run(work, PYLOCK)
            outcomes["sdist"] = run(work, SDIST)
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"], "WheelFilename 已导出，属性、构建号、校验行为均正确")
    check("selftest_passes", outcomes["selftest"], "项目自带的 selftest.py 运行通过")
    check("pylock_callers", outcomes["pylock"],
          "Pylock.from_dict 与 Pylock.select 中调用该接口的位置仍能正常工作")
    check("sdist_untouched", outcomes["sdist"], "parse_sdist_filename 的行为未被改动")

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
