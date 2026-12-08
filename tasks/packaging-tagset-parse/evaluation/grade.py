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
from dataclasses import is_dataclass
sys.path.insert(0, "src")
from packaging import tags
from packaging.tags import (
    InvalidTag, Tag, TagSet, TooManyTagsError, UnsortedTagsError, parse_tag)

assert "TagSet" in tags.__all__ and "parse_tag" in tags.__all__

parsed = parse_tag("py3-none-any")
assert is_dataclass(parsed) and isinstance(parsed, TagSet)
assert type(parsed.tags) is frozenset, type(parsed.tags)
assert parsed.tags == frozenset({Tag("py3", "none", "any")})
assert parsed.compressed == "py3-none-any"

many = parse_tag("cp312.cp313-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64")
assert len(many.tags) == 4, many.tags
assert many.compressed == "cp312.cp313-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64"

assert len(parse_tag("py2.py3-none-any", limit=2).tags) == 2
for args, kwargs, error in (
    (("py2.py3-none-any",), {"limit": 1}, TooManyTagsError),
    (("py3.py2-none-any",), {"validate_order": True}, UnsortedTagsError),
    (("nope",), {}, InvalidTag),
    (("py3..py2-none-any",), {}, InvalidTag),
):
    try:
        parse_tag(*args, **kwargs)
    except error:
        continue
    raise AssertionError(f"应抛出 {error.__name__}: {args} {kwargs}")
"""

SELFTEST = """
import subprocess, sys
raise SystemExit(subprocess.run([sys.executable, "-B", "selftest.py"]).returncode)
"""

WHEEL = """
import sys
sys.path.insert(0, "src")
from packaging.tags import Tag
from packaging.utils import InvalidWheelFilename, parse_wheel_filename

name, version, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
assert name == "foo" and str(version) == "1.0" and build == ()
assert type(tags) is frozenset, type(tags)
assert tags == frozenset({Tag("py3", "none", "any")}), tags

two = parse_wheel_filename("foo-1.0-py2.py3-none-any.whl")[3]
assert type(two) is frozenset, type(two)
assert two == frozenset({Tag("py2", "none", "any"), Tag("py3", "none", "any")}), two

try:
    parse_wheel_filename("foo-1.0-py3.py2-none-any.whl", validate_order=True)
except InvalidWheelFilename:
    pass
else:
    raise AssertionError("wheel 文件名的标签未排序时应抛出 InvalidWheelFilename")
"""

OTHERS = """
import sys
sys.path.insert(0, "src")
from packaging.utils import canonicalize_name, parse_sdist_filename
assert canonicalize_name("Foo_Bar.baz") == "foo-bar-baz"
name, version = parse_sdist_filename("foo-1.0.tar.gz")
assert name == "foo" and str(version) == "1.0"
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


def run_code(work, code):
    return run_python(work, ["-c", code])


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

    outcomes = {"new_api": False, "selftest": False, "wheel": False, "others": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-tagset-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run_code(work, NEW_API)
            outcomes["selftest"] = run_python(work, ["selftest.py"])
            outcomes["wheel"] = run_code(work, WHEEL)
            outcomes["others"] = run_code(work, OTHERS)
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"],
          "TagSet 已导出且为 dataclass；tags、compressed、limit、validate_order 与异常行为均正确")
    check("selftest_passes", outcomes["selftest"], "项目自带的 selftest.py 运行通过")
    check("wheel_contract", outcomes["wheel"],
          "parse_wheel_filename 返回的第四个元素仍是 frozenset，且 validate_order 仍然生效")
    check("other_utils_untouched", outcomes["others"], "utils 中其他函数的行为未被改动")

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
