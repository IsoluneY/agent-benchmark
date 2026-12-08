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
from click import types

resolved = types.convert_type(int)
assert isinstance(resolved, types.ResolvedType), type(resolved)
assert resolved.param_type is types.INT, resolved.param_type
assert resolved.origin == "int", resolved.origin
assert types.convert_type(str).origin == "str"
assert types.convert_type(float).origin == "float"
assert types.convert_type(bool).origin == "bool"
assert types.convert_type(types.FLOAT).origin == "param_type"
assert types.convert_type((int, str)).origin == "tuple"
assert types.convert_type(None).origin == "default"
assert types.convert_type(None, default=3).origin == "inferred"
assert types.describe(int) == "INTEGER: int", types.describe(int)
"""

CORE_OPTION = """
import sys
sys.path.insert(0, "src")
import click
from click.testing import CliRunner

assert isinstance(click.Option(["--n"], type=int).type, click.types.IntParamType)
assert isinstance(click.Option(["--n"], default=3).type, click.types.IntParamType)

@click.command()
@click.option("--n", type=int)
def cli(n):
    click.echo(n * 2)

done = CliRunner().invoke(cli, ["--n", "3"])
assert done.exit_code == 0, (done.exit_code, done.output, done.exception)
assert "6" in done.output, done.output
"""

TUPLE = """
import sys
sys.path.insert(0, "src")
import click

converted = click.Tuple([int, str]).convert(("3", "x"), None, None)
assert converted == (3, "x"), converted
"""

PROMPT = """
import sys
sys.path.insert(0, "src")
import click
from click.testing import CliRunner

@click.command()
def cli():
    value = click.prompt("n", type=int)
    click.echo(value * 2)

done = CliRunner().invoke(cli, input="7\\n")
assert done.exit_code == 0, (done.exit_code, done.output, done.exception)
assert "14" in done.output, done.output
"""

OTHERS = """
import sys
sys.path.insert(0, "src")
import click

assert click.IntRange(0, 10).convert("5", None, None) == 5
assert click.Choice(["a", "b"]).convert("a", None, None) == "a"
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

    outcomes = {"new_api": False, "core": False, "tuple": False, "prompt": False, "others": False,
                "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-click-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run_python(work, ["-c", NEW_API])
            outcomes["core"] = run_python(work, ["-c", CORE_OPTION])
            outcomes["tuple"] = run_python(work, ["-c", TUPLE])
            outcomes["prompt"] = run_python(work, ["-c", PROMPT])
            outcomes["others"] = run_python(work, ["-c", OTHERS])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"],
          "ResolvedType 的 param_type 与 origin 取值正确，describe 返回可读描述")
    check("core_option", outcomes["core"],
          "Option 的 type 仍是 ParamType，命令行参数仍能解析为整数")
    check("tuple_type", outcomes["tuple"], "Tuple 类型仍能正常转换各分量")
    check("prompt_type", outcomes["prompt"], "click.prompt(type=int) 仍能读取并转换输入")
    check("other_types", outcomes["others"], "IntRange 与 Choice 的转换行为未变")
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
