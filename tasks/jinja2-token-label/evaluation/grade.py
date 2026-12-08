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
from jinja2.lexer import (
    TOKEN_EOF, TOKEN_NAME, Token, TokenLabel, describe_token, describe_token_expr)

label = describe_token(Token(1, TOKEN_NAME, "foo"))
assert isinstance(label, TokenLabel), type(label)
assert label.text == "foo", label
assert label.kind == TOKEN_NAME, label
assert describe_token(Token(1, TOKEN_EOF, "")).text == "end of template"
expr = describe_token_expr("name:bar")
assert isinstance(expr, TokenLabel) and expr.text == "bar" and expr.kind == "name", expr
"""

TOKEN_STR = """
import sys
sys.path.insert(0, "src")
from jinja2.lexer import TOKEN_NAME, Token
assert str(Token(1, TOKEN_NAME, "foo")) == "foo"
"""

SYNTAX_ERROR = """
import sys
sys.path.insert(0, "src")
from jinja2 import Template, TemplateSyntaxError
try:
    Template("{{ 1 + }}")
except TemplateSyntaxError as error:
    assert "'end of print statement'" in error.message, error.message
else:
    raise AssertionError("语法错误应当抛出 TemplateSyntaxError")
"""

RENDER = """
import sys
sys.path.insert(0, "src")
from jinja2 import Template
assert Template("{{ 1 + 1 }}").render() == "2"
assert Template("{% for x in xs %}{{ x }},{% endfor %}").render(xs=[1, 2]) == "1,2,"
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

    outcomes = {"new_api": False, "token_str": False, "syntax": False, "render": False,
                "selftest": False}
    if project.is_dir():
        holder = tempfile.TemporaryDirectory(prefix="hw3-jinja-")
        try:
            work = Path(holder.name) / "project"
            shutil.copytree(project, work)
            for cache in list(work.rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            outcomes["new_api"] = run_python(work, ["-c", NEW_API])
            outcomes["token_str"] = run_python(work, ["-c", TOKEN_STR])
            outcomes["syntax"] = run_python(work, ["-c", SYNTAX_ERROR])
            outcomes["render"] = run_python(work, ["-c", RENDER])
            outcomes["selftest"] = run_python(work, ["selftest.py"])
        finally:
            holder.cleanup()

    check("new_api", outcomes["new_api"],
          "两个描述函数返回 TokenLabel，text 与 kind 取值正确")
    check("token_str", outcomes["token_str"], "str(token) 仍返回原来那句话")
    check("syntax_error", outcomes["syntax"],
          "语法错误信息仍包含 'end of print statement' 这样的原文")
    check("render_unchanged", outcomes["render"], "正常模板的渲染结果不变")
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
