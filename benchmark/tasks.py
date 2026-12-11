import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parent.parent
SAMPLE = "demo-dispatch-reconciliation"
TASK_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
TOOL_NAMES = {"read", "bash", "edit", "write"}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def tool_env():
    # Allow the shell and standard runtimes to start without forwarding API keys or personal settings.
    names = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
             "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"}
    return {key: value for key, value in os.environ.items() if key.upper() in names}


def component(task, script, workspace):
    return subprocess.run(
        [sys.executable, "-B", str(task / "evaluation" / script), str(workspace.resolve())],
        cwd=workspace, env=tool_env(), capture_output=True, encoding="utf-8",
        errors="replace", timeout=45, check=False,
    )


def grade(task, workspace):
    result = component(task, "grade.py", workspace)
    if result.returncode not in {0, 1}:
        raise ValueError(f"评分器退出码 {result.returncode}。请检查评分器实现。")
    try:
        report = json.loads(result.stdout)
        checks = report["checks"]
        if not isinstance(checks, list) or not checks or not all(
            isinstance(check["id"], str) and check["id"] and type(check["passed"]) is bool
            and isinstance(check["detail"], str) for check in checks
        ):
            raise ValueError("invalid checks")
        if len({check["id"] for check in checks}) != len(checks):
            raise ValueError("duplicate check ID")
        earned = sum(check["passed"] for check in checks)
        passed = earned == len(checks)
        if report["passed"] is not passed or (result.returncode == 0) != passed:
            raise ValueError("inconsistent verdict")
    except (ValueError, TypeError, KeyError) as error:
        raise ValueError("评分器输出不符合 JSON 和退出码契约。") from error
    return {"passed": passed, "earned": earned, "possible": len(checks), "checks": checks}


def load_task(task_id):
    if not TASK_ID.fullmatch(task_id):
        raise ValueError("题目 ID 须使用小写字母、数字和连字符。")
    task = ROOT / "tasks" / task_id
    spec = read_json(task / "task.json")
    if spec["id"] != task_id or type(spec["revision"]) is not int or spec["revision"] < 1:
        raise ValueError("题目 ID 或 revision 无效。")
    for name in ("title", "deliverable", "negative_check"):
        if not isinstance(spec[name], str) or not spec[name].strip():
            raise ValueError(f"需要填写 task.json 的 {name} 字段。")
    if not isinstance(spec["tags"], list) or not spec["tags"] or not all(
        isinstance(tag, str) and tag.strip() for tag in spec["tags"]
    ):
        raise ValueError("至少填写一个有效能力标签。")
    for name in ("prompt.md", "evaluation/reference.py", "evaluation/negative.py", "evaluation/grade.py"):
        if not (task / name).read_text(encoding="utf-8").strip():
            raise ValueError(f"{name} 不能为空。")
    if not (task / "inputs").is_dir():
        raise ValueError("缺少 inputs/。")
    if "network" in spec and type(spec["network"]) is not bool:
        raise ValueError("task.json 的 network 必须是布尔值。")
    tools = spec.get("tools")
    if tools is not None:
        if not isinstance(tools, list) or not tools:
            raise ValueError("task.json 的 tools 必须是非空列表。")
        if not all(isinstance(tool, str) and tool in TOOL_NAMES for tool in tools):
            raise ValueError(f"task.json 的 tools 只能取 {sorted(TOOL_NAMES)}。")
        if len(set(tools)) != len(tools):
            raise ValueError("task.json 的 tools 不能重复。")
    return task, spec


def prepare(task, workspace):
    inputs = task / "inputs"
    if inputs.is_symlink() or inputs.is_junction() or any(
        path.is_symlink() or path.is_junction() or not (path.is_file() or path.is_dir())
        for path in inputs.rglob("*")
    ):
        raise ValueError("题目输入只接受普通目录和文件。")
    shutil.copytree(inputs, workspace / "inputs")


def check(task, spec):
    reports = {}
    for script in ("reference.py", "negative.py"):
        with tempfile.TemporaryDirectory(prefix="hw3-check-") as temp:
            workspace = Path(temp)
            prepare(task, workspace)
            result = component(task, script, workspace)
            if result.returncode:
                raise ValueError(f"{script} 退出码 {result.returncode}。请直接运行该脚本排查。")
            reports[script] = grade(task, workspace)

    negative = reports["negative.py"]
    verified = reports["reference.py"]["passed"] and not negative["passed"] and any(
        check["id"] == spec["negative_check"] and not check["passed"] for check in negative["checks"]
    )
    print(json.dumps({"verified": verified, **reports}, ensure_ascii=True, indent=2))
    return 0 if verified else 1


def new_run(task_id):
    time = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = ROOT / "runs" / f"{time}-{task_id}-{uuid4().hex[:8]}"
    run.mkdir(parents=True)
    return run
