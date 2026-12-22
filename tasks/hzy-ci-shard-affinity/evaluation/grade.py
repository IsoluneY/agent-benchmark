"""Grade the saved report against a frozen, task-specific acceptance fixture."""

import json
from pathlib import Path
import sys


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def regular_file(path):
    return not path.is_symlink() and path.is_file()


def grade(workspace):
    evaluation = Path(__file__).resolve().parent
    expected = load(evaluation / "expected.json")
    descriptions = load(evaluation / "checks.json")
    trusted_inputs = evaluation.parent / "inputs"
    inputs = workspace / "inputs"
    filenames = {path.name for path in trusted_inputs.iterdir()}
    unchanged = (
        inputs.is_dir()
        and not inputs.is_symlink()
        and {path.name for path in inputs.iterdir()} == filenames
        and all(regular_file(inputs / name) and (inputs / name).read_bytes() ==
                (trusted_inputs / name).read_bytes() for name in filenames)
    )
    path = workspace / "out" / "report.json"
    try:
        actual = load(path) if not path.parent.is_symlink() and regular_file(path) else None
        canonical(actual)
    except (OSError, ValueError, RecursionError):
        actual = None
    valid = isinstance(actual, dict) and actual.keys() == expected.keys()
    checks = [
        {"id": "inputs_preserved", "passed": unchanged, "detail": "原始输入保持完整"},
        {"id": "report_structure", "passed": valid, "detail": "JSON 有效，顶层字段完整且唯一"},
    ]
    for key, detail in descriptions.items():
        correct = valid and canonical(actual[key]) == canonical(expected[key])
        checks.append({"id": key, "passed": correct, "detail": detail})
    return {"passed": all(check["passed"] for check in checks), "checks": checks}


if __name__ == "__main__":
    report = grade(Path(sys.argv[1]))
    print(json.dumps(report, ensure_ascii=True))
    sys.exit(0 if report["passed"] else 1)
