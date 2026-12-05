import argparse
import json
import subprocess
import sys
from pathlib import Path

from scripts.tasks import SAMPLE, check, grade, load_task


def main():
    parser = argparse.ArgumentParser(description="作业三题目验证与 Pi 基线")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "grade", "smoke", "baseline"):
        command = commands.add_parser(name)
        command.add_argument("task_id")
        if name == "grade":
            command.add_argument("--workspace", type=Path, required=True)
        if name == "baseline":
            command.add_argument("--allow-paid", action="store_true")
    args = parser.parse_args()

    try:
        task, spec = load_task(args.task_id)
        if args.command == "check":
            return check(task, spec)
        if args.command == "grade":
            report = grade(task, args.workspace.resolve(strict=True))
            print(json.dumps(report, ensure_ascii=True, indent=2))
            return 0 if report["passed"] else 1
        if args.command == "smoke" and args.task_id != SAMPLE:
            raise ValueError(f"模拟模型只支持 {SAMPLE}。新题请使用 check。")
        if args.command == "baseline" and not args.allow_paid:
            raise ValueError("真实模型会计费。确认供应商账单条件后使用 --allow-paid。")

        from scripts.baseline import run_baseline

        return run_baseline(task, spec, mock=args.command == "smoke")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"工程检查失败：{error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
