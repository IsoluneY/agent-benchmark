import argparse
import json
import subprocess
import sys
from pathlib import Path

from benchmark.tasks import SAMPLE, check, grade, load_task


def main():
    parser = argparse.ArgumentParser(description="作业三题目验证与 Pi 基线")
    commands = parser.add_subparsers(dest="command", required=True)
    auth = commands.add_parser("auth", help="保存、查看状态或清除本机 DeepSeek 凭据")
    auth.add_argument("action", choices=("set", "status", "clear"))
    commands.add_parser("summary", help="分开汇总正式题、候选题、超时探索及其他记录")
    export = commands.add_parser("export", help="将本机运行结果整理到 results/，随题目提交")
    export.add_argument("run_directory", type=Path)
    descriptions = {
        "check": "运行参考解和反例，验证评分器",
        "grade": "对已有工作目录重新评分",
        "smoke": "用本地模拟接口跑通 Pi 流程",
        "baseline": "用真实模型运行 Pi，需要 API Key",
    }
    for name, description in descriptions.items():
        command = commands.add_parser(name, help=description)
        command.add_argument("task_id")
        if name == "grade":
            command.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()

    try:
        if args.command == "auth":
            from benchmark.credentials import manage_credentials

            return manage_credentials(args.action)
        if args.command == "summary":
            from benchmark.summary import summarize

            print(json.dumps(summarize(), ensure_ascii=True, indent=2))
            return 0
        if args.command == "export":
            from benchmark.results import export_run

            return export_run(args.run_directory)
        task, spec = load_task(args.task_id)
        if args.command == "check":
            return check(task, spec)
        if args.command == "grade":
            report = grade(task, args.workspace.resolve(strict=True))
            print(json.dumps(report, ensure_ascii=True, indent=2))
            return 0 if report["passed"] else 1
        if args.command == "smoke" and args.task_id != SAMPLE:
            raise ValueError(f"模拟模型只支持 {SAMPLE}。新题请使用 check。")
        from benchmark.runner import run_baseline

        return run_baseline(task, spec, mock=args.command == "smoke")
    except KeyboardInterrupt:
        print("运行已取消。", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"工程检查失败：{error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
