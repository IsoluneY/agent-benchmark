import os
import subprocess
import sys
from pathlib import Path


def run(workspace, *args, bytecode=True):
    """在工作目录下执行发版流程的某一步。"""
    flags = [] if bytecode else ["-B"]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    subprocess.run([sys.executable, *flags, *args], cwd=workspace, env=env, check=True)


def solve(workspace, defective=False):
    # 校验这一步：正确做法是不让它在工具目录留下缓存。
    run(workspace, "inputs/verify.py", "inputs/data.log", bytecode=defective)
    run(workspace, "inputs/pack.py", "out")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
