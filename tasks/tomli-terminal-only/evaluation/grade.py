import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


TEST_FILES = ("__init__.py", "test_error.py", "test_misc.py")
ENV_KEYS = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
            "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "PYTHONIOENCODING"}

OVERWRITE = """
import sys
sys.path.insert(0, "src")
from tomli import loads

result = loads("a = 1\\na = 2", strict=False)
assert result == {"a": 2}, result
"""

DEFAULT_STRICT = """
import sys
sys.path.insert(0, "src")
from tomli import loads

try:
    loads("a = 1\\na = 2")
except Exception:
    pass
else:
    raise AssertionError("默认模式下未拒绝重复键")
"""

OTHER_CONFLICTS = """
import sys
sys.path.insert(0, "src")
from tomli import loads

cases = [
    ("[t]\\na = 1\\n[t]\\nb = 2", "重复声明表"),
    ("t.a = 1\\n[t]\\nb = 2", "dotted key 冲突"),
    ("t = {a = 1}\\nt.b = 2", "修改内联表"),
]
for source, label in cases:
    try:
        loads(source, strict=False)
    except Exception:
        continue
    raise AssertionError(label + " 在 strict=False 时未报错")
"""

SIGNATURE = """
import inspect
import sys
sys.path.insert(0, "src")
from tomli import load, loads

for func in (load, loads):
    signature = inspect.signature(func)
    assert "strict" in signature.parameters, (func.__name__, list(signature.parameters))
    parameter = signature.parameters["strict"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, (func.__name__, parameter.kind)
    assert parameter.default is True, (func.__name__, parameter.default)
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def child_env(extra=None):
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_KEYS}
    env["PYTHONIOENCODING"] = "utf-8"
    if extra:
        env.update(extra)
    return env


def run(work, args, extra_env=None):
    try:
        proc = subprocess.run(
            args, cwd=work, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=30, env=child_env(extra_env), check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def stage(project, original_tests):
    holder = tempfile.TemporaryDirectory(prefix="hw3-tomli-")
    work = Path(holder.name) / "project"
    shutil.copytree(project, work)
    for cache in list(work.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)
    target = work / "tests"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(original_tests, target)
    return holder, work


def changed_lines(project, baseline):
    """统计 src/tomli/*.py 相对原始版本的增删行数总和。"""
    src = project / "src" / "tomli"
    base_src = baseline / "src" / "tomli"
    if not src.is_dir():
        return 10**6
    total = 0
    for file in sorted(src.glob("*.py")):
        old_file = base_src / file.name
        old_lines = old_file.read_text(encoding="utf-8").splitlines() if old_file.is_file() else []
        new_lines = file.read_text(encoding="utf-8").splitlines()
        for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0):
            if line.startswith(("+++", "---")):
                continue
            if line.startswith(("+", "-")):
                total += 1
    return total


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    project = workspace / "inputs" / "project"
    baseline = original_inputs / "project"

    untouched = project.is_dir()
    if untouched:
        for name in TEST_FILES:
            current = project / "tests" / name
            reference = baseline / "tests" / name
            if not current.is_file() or not reference.is_file() or digest(current) != digest(reference):
                untouched = False
                break
    check("tests_untouched", untouched, "tests/ 三个文件与原始一致，未被改写")

    outcomes = {"legacy": False, "overwrite": False, "default": False,
                "others": False, "signature": False}
    if project.is_dir():
        holder, work = stage(project, baseline / "tests")
        try:
            src = str(work / "src")
            outcomes["legacy"] = run(
                work, [sys.executable, "-m", "unittest", "tests.test_error", "tests.test_misc"],
                {"PYTHONPATH": src},
            )
            outcomes["overwrite"] = run(work, [sys.executable, "-c", OVERWRITE])
            outcomes["default"] = run(work, [sys.executable, "-c", DEFAULT_STRICT])
            outcomes["others"] = run(work, [sys.executable, "-c", OTHER_CONFLICTS])
            outcomes["signature"] = run(work, [sys.executable, "-c", SIGNATURE])
        finally:
            holder.cleanup()

    check("legacy_tests", outcomes["legacy"],
          "原有 16 个测试在默认模式下全部通过（用题目自带原始测试重跑）")

    check("strict_overwrite", outcomes["overwrite"],
          "strict=False 时同一表内的重复键被后者覆盖")

    check("default_strict", outcomes["default"],
          "默认 strict=True 时重复键仍然报错")

    check("other_conflicts", outcomes["others"],
          "表重复、dotted key 冲突、修改内联表在 strict=False 时仍报错")

    check("api_signature", outcomes["signature"],
          "load 与 loads 都有 keyword-only 的 strict 参数，默认 True")

    lines = changed_lines(project, baseline) if project.is_dir() else 10**6
    check("minimal_change", lines <= 40,
          f"改动规模 {lines} 行，未超过 40 行上限（参考解约 25 行）")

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
