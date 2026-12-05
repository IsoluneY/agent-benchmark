"""Prepare a run's evidence for committing alongside its task."""

import gzip
import json
import os
import re
import tempfile
from pathlib import Path

from benchmark.tasks import ROOT, TASK_ID, read_json


SECRET = re.compile(rb"(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})|-----BEGIN [A-Z ]*PRIVATE KEY-----")
FILES = ("config.json", "result.json", "score.json", "requests.json", "prompt.md", "trace.jsonl", "stderr.log")


def export_run(source):
    source = source.resolve(strict=True)
    if source.parent != (ROOT / "runs").resolve():
        raise ValueError("请指定本仓库 runs/ 下的一次运行目录。")
    config = read_json(source / "config.json")
    result = read_json(source / "result.json")
    task_id = config["task"]["id"]
    if not TASK_ID.fullmatch(task_id) or config["mode"] not in {"mock", "live"}:
        raise ValueError("运行记录缺少有效的题目 ID 或模式。")
    if not isinstance(result.get("status"), str):
        raise ValueError("运行尚未生成有效结果。")

    destination = ROOT / "results" / task_id / source.name
    for directory in (ROOT / "results", destination.parent):
        if directory.is_symlink() or directory.is_junction():
            raise ValueError("results/ 必须使用普通目录。")
    if destination.exists():
        raise ValueError("这次运行已导出。每次记录使用独立目录，请保留已有结果。")
    user_home = str(Path.home())
    home_variants = {user_home, user_home.replace("\\", "/"), json.dumps(user_home)[1:-1]}
    keys = [value.encode() for name, value in os.environ.items()
            if name.upper().endswith(("API_KEY", "ACCESS_TOKEN")) and len(value) >= 12]

    def read_safe(path):
        if path.is_symlink() or path.is_junction() or not path.is_file():
            raise ValueError("结果目录包含链接或非常规文件。")
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("单个结果文件超过 64 MiB，请精简后再提交。")
        data = path.read_bytes()
        if SECRET.search(data) or any(key in data for key in keys):
            raise ValueError(f"发现疑似凭据，导出已停止。请检查 {path.relative_to(source)}。")
        return data

    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="export-", dir=local) as temporary:
        package = Path(temporary) / "package"
        package.mkdir()
        for name in FILES:
            path = source / name
            if not path.exists():
                continue
            text = read_safe(path).decode("utf-8")
            for value in sorted(home_variants, key=len, reverse=True):
                text = text.replace(value, "<USER_HOME>")
            data = text.encode("utf-8")
            if name == "trace.jsonl":
                (package / "trace.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
            else:
                target = "stderr.txt" if name == "stderr.log" else name
                (package / target).write_bytes(data)

        workspace = source / "workspace"
        if workspace.exists():
            if workspace.is_symlink() or workspace.is_junction():
                raise ValueError("工作目录不能是链接。")
            for path in workspace.rglob("*"):
                if path.is_symlink() or path.is_junction():
                    raise ValueError("工作目录包含链接。")
                target = package / path.relative_to(source)
                if path.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    data = read_safe(path)
                    if any(value.encode() in data for value in home_variants):
                        raise ValueError(f"产物含用户目录，需检查后再提交。文件为 {path.relative_to(source)}。")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)

        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(package, destination)
    print(f"可提交的运行结果 {destination.relative_to(ROOT)}")
    return 0
