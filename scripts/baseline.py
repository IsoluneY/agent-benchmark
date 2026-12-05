import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from scripts.gateway import model_gateway
from scripts.mock_model import make_mock
from scripts.tasks import ROOT, component, grade, new_run, prepare, read_json, tool_env, write_json


PI = ROOT / "node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js"
SWITCHES = ["--print", "--mode", "json", "--no-session", "--no-extensions", "--no-mcp",
            "--no-skills", "--no-prompt-templates", "--no-context-files", "--no-approve", "--offline"]


def provider(mock):
    if mock:
        return None, None, "local-mock"
    key = os.getenv("HW3_API_KEY", "").strip()
    base = os.getenv("HW3_API_BASE_URL", "").strip().rstrip("/")
    if not key or not base:
        raise ValueError("请在当前 shell 设置 HW3_API_KEY 和 HW3_API_BASE_URL。")
    try:
        url = urlsplit(base)
        valid = (url.scheme == "https" and url.hostname and not url.username and not url.password
                 and not url.query and not url.fragment and url.path.endswith("/v1"))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("HW3_API_BASE_URL 须为 HTTPS 的 OpenAI 兼容 /v1 基础地址。")
    route = os.getenv("HW3_ROUTE_LABEL", "course-compatible").strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", route):
        raise ValueError("HW3_ROUTE_LABEL 须为简短的公共标签，只用小写英文字母、数字和连字符。")
    return base + "/chat/completions", key, route


def task_digest(task):
    digest = hashlib.sha256()
    for path in sorted(task.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(path.relative_to(task).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def repository_revision():
    git = shutil.which("git")
    if git is None:
        return None
    try:
        commit = subprocess.check_output([git, "rev-parse", "HEAD"], cwd=ROOT,
                                         stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
        changes = subprocess.check_output([git, "status", "--porcelain"], cwd=ROOT,
                                          stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return {"commit": commit, "working_tree_changed": bool(changes)}


def pi_arguments(agent_dir, base, config, tools):
    model = {
        "id": config["model"], "name": config["model"], "reasoning": True, "input": ["text"],
        "contextWindow": config["context_window"], "maxTokens": config["max_completion_tokens"],
        "compat": {"thinkingFormat": "qwen", "supportsDeveloperRole": False,
                   "maxTokensField": "max_completion_tokens", "supportsStore": False,
                   "supportsStrictMode": False},
    }
    write_json(agent_dir / "models.json", {"providers": {"hw3": {
        "baseUrl": base, "apiKey": "local-pi", "api": config["api"], "models": [model],
    }}})
    write_json(agent_dir / "settings.json", {
        "quietStartup": True, "retry": {"enabled": False}, "compaction": {"enabled": False},
    })
    flags = [*SWITCHES, "--model", "hw3/" + config["model"], "--thinking", config["thinking"],
             "--tools", ",".join(tools)]
    return flags, model


def execute(args, workspace, env, run, timeout):
    with (run / "trace.jsonl").open("wb") as trace, (run / "stderr.log").open("wb") as stderr:
        options = (dict(creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt"
                   else dict(start_new_session=True))
        with subprocess.Popen(args, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                              stdout=trace, stderr=stderr, **options) as process:
            interrupted = None
            try:
                process.wait(timeout=timeout)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   capture_output=True, timeout=10, check=False)
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=10)
                interrupted = "timeout" if isinstance(error, subprocess.TimeoutExpired) else "cancelled"
            return process.returncode, interrupted


def trace_stats(path):
    stats = {"agent_end": False, "assistant_stop": None, "tool_calls": 0, "invalid_lines": 0,
             "usage": dict(input=0, output=0, cacheRead=0, cacheWrite=0), "usage_events": 0}
    with path.open(encoding="utf-8", errors="replace") as trace:
        for line in trace:
            try:
                event = json.loads(line)
                kind = event["type"]
            except (ValueError, TypeError, KeyError):
                stats["invalid_lines"] += 1
                continue
            if kind == "agent_end":
                stats["agent_end"] = True
            if kind == "tool_execution_end":
                stats["tool_calls"] += 1
            if kind == "message_end" and event["message"].get("role") == "assistant":
                message = event["message"]
                stats["assistant_stop"] = message.get("stopReason")
                usage = message.get("usage")
                if usage:
                    stats["usage_events"] += 1
                    for field in stats["usage"]:
                        stats["usage"][field] += usage.get(field, 0)
    return stats


def capture(source, destination):
    """Save ordinary files only, without dereferencing links created by the agent."""
    remaining = 32 * 1024 * 1024
    files_left = 2000
    omitted = False
    for root, directories, files in os.walk(source):
        root = Path(root)
        for name in list(directories):
            path = root / name
            if path.is_symlink() or path.is_junction():
                directories.remove(name)
                omitted = True
        target = destination / root.relative_to(source)
        target.mkdir(parents=True, exist_ok=True)
        for name in files:
            file = root / name
            if file.is_symlink() or file.is_junction() or not file.is_file():
                omitted = True
                continue
            size = file.stat().st_size
            if size > remaining or not files_left:
                omitted = True
                continue
            shutil.copyfile(file, target / name)
            remaining -= size
            files_left -= 1
    return omitted


def result_status(evidence, trace, returncode, interrupted, omitted, mock):
    if interrupted:
        return interrupted
    if evidence["budget_exhausted"]:
        return "request_limit"
    if any(request["status"] != 200 for request in evidence["requests"]):
        return "mock_error" if mock else "provider_error"
    if returncode or not trace["agent_end"] or trace["assistant_stop"] in {None, "error", "aborted"}:
        return "agent_error"
    if mock and (len(evidence["requests"]) != 4 or trace["tool_calls"] != 4):
        return "mock_error"
    if omitted:
        return "artifact_error"
    return "completed"


def run_baseline(task, spec, mock):
    upstream, key, route = provider(mock)
    node = shutil.which("node")
    if not node or not PI.is_file():
        raise ValueError("请安装 Node.js，并在仓库根目录按 README 安装锁定的 Pi 依赖。")
    config = read_json(ROOT / "configs/baseline.json")
    run = new_run(spec["id"])
    started = time.monotonic()
    shell_tool = config["windows_shell_tool"] if os.name == "nt" else "bash"
    tools = [shell_tool if tool == "bash" else tool for tool in config["tools"]]
    result = {"status": "setup_error", "score": None}
    print(f"运行记录 {run.relative_to(ROOT)}", flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix="hw3-pi-") as temp:
            workspace = Path(temp) / "workspace"
            agent_dir = Path(temp) / "pi-config"
            home = Path(temp) / "home"
            for directory in (workspace, agent_dir, home):
                directory.mkdir()
            env = {**tool_env(), "PI_CODING_AGENT_DIR": str(agent_dir), "PI_TELEMETRY": "off",
                   "HOME": str(home), "USERPROFILE": str(home)}
            observed = subprocess.check_output([node, str(PI), "--version"], cwd=workspace,
                                               env=env, text=True, timeout=20).strip()
            if observed != config["pi_version"]:
                raise ValueError(f"Pi 版本应为 {config['pi_version']}，实际为 {observed}。")
            node_version = subprocess.check_output([node, "--version"], env=env, text=True, timeout=10).strip()
            prepare(task, workspace)
            shutil.copyfile(task / "prompt.md", run / "prompt.md")
            mock_reply = None
            if mock:
                fixture_path = Path(temp) / "fixture"
                fixture_path.mkdir()
                prepare(task, fixture_path)
                if component(task, "reference.py", fixture_path).returncode or not grade(task, fixture_path)["passed"]:
                    raise ValueError("模拟服务依赖样例参考产物。请先运行 check。")
                fixture = {file.name: file.read_text(encoding="utf-8") for file in (fixture_path / "out").iterdir()}
                mock_reply = make_mock(config, shell_tool, fixture)

            with model_gateway(config, upstream, key, mock_reply) as (base, evidence):
                switches, model = pi_arguments(agent_dir, base, config, tools)
                write_json(run / "config.json", {
                    "mode": "mock" if mock else "paid", "route_label": route, "task": spec,
                    "task_sha256": task_digest(task), "pi_observed_version": observed, "node": node_version,
                    "python": platform.python_version(), "platform": platform.system(),
                    "machine_architecture": platform.machine(), "baseline": config, "cli_flags": switches,
                    "revision": repository_revision(), "pi_model": model,
                    "settings": read_json(agent_dir / "settings.json"),
                })
                args = [node, str(PI), *switches, (task / "prompt.md").read_text(encoding="utf-8")]
                code, interrupted = execute(args, workspace, env, run, config["timeout_seconds"])
            write_json(run / "requests.json", evidence)
            stats = trace_stats(run / "trace.jsonl")
            artifacts = run / "workspace"
            omitted = capture(workspace, artifacts)
            status = result_status(evidence, stats, code, interrupted, omitted, mock)
            result.update(status=status, pi_exit_code=code, trace=stats, artifacts_omitted=omitted)
            if not omitted:
                result["status"] = "grader_error" if status == "completed" else status
                result["score"] = grade(task, artifacts)
                result["status"] = status
            if result["score"] is not None:
                write_json(run / "score.json", result["score"])
    finally:
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        write_json(run / "result.json", result)

    score = result["score"]
    print(f"状态 {result['status']}" + (f"，评分 {score['earned']}/{score['possible']}" if score else ""))
    if result["status"] != "completed":
        return 2
    return 0 if score and score["passed"] else 1
