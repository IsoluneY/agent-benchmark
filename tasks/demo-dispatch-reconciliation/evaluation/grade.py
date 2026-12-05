import csv
import json
import sys
from pathlib import Path


EXPECTED = [
    ["shipment_id", "depot", "status", "approved_cents"],
    ["S-101", "east", "pay", "2000"],
    ["S-102", "east", "review", "0"],
    ["S-103", "east", "pay", "1500"],
    ["S-104", "west", "review", "0"],
    ["S-105", "east", "not_dispatched", "0"],
    ["S-106", "west", "pay", "3800"],
    ["S-107", "west", "pay", "1131"],
    ["S-108", "east", "not_dispatched", "0"],
]
SUMMARY = {
    "cutoff_utc": "2026-11-30T10:15:00Z",
    "counts": {"pay": 4, "review": 2, "not_dispatched": 2},
    "payable_cents": 8431,
    "unmatched_dispatch_ids": ["S-109"],
}


def input_files(directory):
    return {
        file.relative_to(directory).as_posix(): file.read_bytes()
        for file in directory.rglob("*") if file.is_file() and not file.is_symlink()
    }


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    actual_inputs = workspace / "inputs"
    preserved = input_files(actual_inputs) == input_files(original_inputs)
    check("inputs_preserved", preserved, "原始资料的文件集合和字节一致")
    try:
        with (workspace / "out/reconciliation.csv").open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file, strict=True))
    except (OSError, ValueError, csv.Error):
        rows = []
    check("reconciliation", rows == EXPECTED, "CSV 表头、排序、状态和实付金额符合规则")

    try:
        text = (workspace / "out/summary.json").read_text(encoding="utf-8-sig")
        summary = json.loads(text, object_pairs_hook=unique_object)
    except (OSError, ValueError):
        summary = None
    # Canonical JSON comparison distinguishes integers from booleans and floats.
    matches_summary = json.dumps(summary, sort_keys=True) == json.dumps(SUMMARY, sort_keys=True)
    check("summary", matches_summary, "JSON 字段、截止时间、计数、总额和孤立发运号符合要求")
    return checks


if __name__ == "__main__":
    checks = grade(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "inputs")
    passed = all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
