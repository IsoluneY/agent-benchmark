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
from packaging.utils import SdistFilename, parse_sdist_filename
from packaging.version import Version

result = parse_sdist_filename("foo-1.0.tar.gz")
assert isinstance(result, SdistFilename), type(result)
assert not isinstance(result, tuple), type(result)
assert result.name == "foo", result.name
assert result.version == Version("1.0"), result.version
assert result.original == "foo-1.0.tar.gz", result.original

zipped = parse_sdist_filename("bar-2.0.zip")
assert zipped.version == Version("2.0") and zipped.original == "bar-2.0.zip"
"""

WHEEL = """
import sys
sys.path.insert(0, "src")
from packaging.tags import Tag
from packaging.utils import parse_wheel_filename

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()
assert type(tags) is frozenset, type(tags)
assert tags == frozenset({Tag("py3", "none", "any")}), tags
"""

PYLOCK = """
import sys
sys.path.insert(0, "src")
from packaging.pylock import Pylock

lock = {
    "lock-version": "1.0",
    "created-by": "grade",
    "packages": [
        {
            "name": "foo",
            "version": "1.0",
            "sdist": {
                "path": "foo-1.0.tar.gz",
                "filename": "foo-1.0.tar.gz",
                "hashes": {"sha256": "0" * 64},
            },
        }
    ],
}
parsed = Pylock.from_dict(lock)
assert parsed.packages[0].name == "foo", parsed.packages[0]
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

    outcomes = {"new_api": False, "wheel": False, "pylock": False, "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-sdist-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run_python(work, ["-c", NEW_API])
            outcomes["wheel"] = run_python(work, ["-c", WHEEL])
            outcomes["pylock"] = run_python(work, ["-c", PYLOCK])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"],
          "parse_sdist_filename 返回 SdistFilename，name/version/original 正确且不可解包")
    check("wheel_untouched", outcomes["wheel"],
          "parse_wheel_filename 的返回值与 frozenset 类型未被改动")
    check("pylock_sdist", outcomes["pylock"],
          "锁文件解析中读取源码包文件名的位置仍能正常工作")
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
