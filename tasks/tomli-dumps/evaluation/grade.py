import base64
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

# 未公开的验收用例：模型只能从需求推断，看不到这些内容。
CASES = {
    "integer": "a = 1",
    "float": "a = 1.5",
    "infinity": "a = inf",
    "boolean": "a = true",
    "basic-string": 'a = "plain"',
    "escape-newline": 'a = "line\\nbreak"',
    "escape-quote": 'a = "quote\\"inside"',
    "escape-backslash": 'a = "back\\\\slash"',
    "escape-tab": 'a = "tab\\there"',
    "unicode": 'a = "中文"',
    "datetime": "a = 1979-05-27T07:32:00Z",
    "local-date": "a = 1979-05-27",
    "local-time": "a = 07:32:00",
    "array": "a = [1, 2, 3]",
    "nested-array": "a = [[1], [2]]",
    "empty-array": "a = []",
    "inline-table": "a = {b = 1}",
    "table": "[t]\na = 1",
    "nested-table": "[t.u]\na = 1",
    "array-of-tables": "[[t]]\na = 1",
    "multi-aot": "[[t]]\na = 1\n[[t]]\na = 2",
    "empty-table": "[t]",
    "quoted-key": '"a b" = 1',
    "dotted-key": "a.b = 1",
}

PAYLOAD = base64.b64encode(json.dumps(CASES, ensure_ascii=False).encode("utf-8")).decode("ascii")

ROUNDTRIP = """
import base64
import json
import sys

sys.path.insert(0, "src")
from tomli import dumps, loads

CASES = json.loads(base64.b64decode("__PAYLOAD__").decode("utf-8"))
bad = []
for name, text in CASES.items():
    try:
        first = loads(text)
        second = loads(dumps(first))
    except Exception as error:
        bad.append((name, type(error).__name__, str(error)[:60]))
        continue
    if second != first:
        bad.append((name, "mismatch", repr(second)[:60]))
if bad:
    raise AssertionError("%d 个用例未往返一致: %s" % (len(bad), bad[:5]))
""".replace("__PAYLOAD__", PAYLOAD)

EXPORTED = """
import sys

sys.path.insert(0, "src")
import tomli

assert "dumps" in getattr(tomli, "__all__", ()), list(getattr(tomli, "__all__", ()))
assert callable(tomli.dumps), type(tomli.dumps)
"""

STDLIB_ONLY = """
import ast
import sys
from pathlib import Path

allowed = set(sys.stdlib_module_names) | {"tomli"}
for path in Path("src/tomli").glob("*.py"):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module.split(".")[0]]
        for name in names:
            if name not in allowed:
                raise AssertionError(f"{path.name} 引入了非标准库依赖: {name}")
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
            errors="replace", timeout=60, env=child_env(extra_env), check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def stage(project, original_tests):
    holder = tempfile.TemporaryDirectory(prefix="hw3-dumps-")
    work = Path(holder.name) / "project"
    shutil.copytree(project, work)
    for cache in list(work.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)
    target = work / "tests"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(original_tests, target)
    return holder, work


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

    outcomes = {"legacy": False, "roundtrip": False, "exported": False, "stdlib": False}
    if project.is_dir():
        holder, work = stage(project, baseline / "tests")
        try:
            src = str(work / "src")
            outcomes["legacy"] = run(
                work, [sys.executable, "-m", "unittest", "tests.test_error", "tests.test_misc"],
                {"PYTHONPATH": src},
            )
            outcomes["roundtrip"] = run(work, [sys.executable, "-c", ROUNDTRIP])
            outcomes["exported"] = run(work, [sys.executable, "-c", EXPORTED])
            outcomes["stdlib"] = run(work, [sys.executable, "-c", STDLIB_ONLY])
        finally:
            holder.cleanup()

    check("legacy_tests", outcomes["legacy"], "原有 16 个测试在默认模式下全部通过")
    check("roundtrip", outcomes["roundtrip"],
          "24 个未公开的 TOML 用例全部满足 loads(dumps(loads(x))) == loads(x)")
    check("exported", outcomes["exported"],
          "tomli.dumps 存在、可调用，且在 __all__ 中导出")
    check("stdlib_only", outcomes["stdlib"], "src/tomli 下未引入非标准库依赖")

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
