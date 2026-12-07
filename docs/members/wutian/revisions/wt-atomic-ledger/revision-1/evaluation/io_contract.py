"""Read-only artifact parsing. This module does not import or execute solutions."""
import csv
import json
import re
from pathlib import Path


def byte_map(directory):
    if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
        return None
    result = {}
    for file in directory.rglob("*"):
        if file.is_symlink() or file.is_junction():
            return None
        if file.is_file():
            result[file.relative_to(directory).as_posix()] = file.read_bytes()
    return result


def inputs_preserved(workspace, original):
    actual = byte_map(workspace / "inputs")
    return actual is not None and actual == byte_map(original)


def ordinary_file(path):
    return path.is_file() and not path.is_symlink() and not path.is_junction()


def read_rows(path, fields, identity, numeric):
    try:
        if not ordinary_file(path) or path.parent.is_symlink() or path.parent.is_junction():
            return None
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            if reader.fieldnames is None or len(reader.fieldnames) != len(fields) or set(reader.fieldnames) != set(fields):
                return None
            result = {}
            for row in reader:
                if set(row) != set(fields) or any(value is None for value in row.values()):
                    return None
                key = row[identity]
                if not key or key in result:
                    return None
                for field in numeric:
                    if not re.fullmatch(r"[+-]?\d+", row[field].strip(), flags=re.ASCII):
                        return None
                    row[field] = int(row[field])
                result[key] = row
            return result
    except (OSError, ValueError, csv.Error, UnicodeError):
        return None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read_object(path):
    try:
        if not ordinary_file(path) or path.parent.is_symlink() or path.parent.is_junction():
            return None
        obj = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                         parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
        return obj if type(obj) is dict else None
    except (OSError, ValueError, UnicodeError):
        return None


def same(expected, actual):
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return set(expected) == set(actual) and all(same(value, actual[key]) for key, value in expected.items())
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(same(left, right) for left, right in zip(expected, actual))
    return expected == actual


def identifiers(obj):
    if type(obj) is not list or any(type(item) is not str for item in obj) or len(set(obj)) != len(obj):
        return None
    return set(obj)


def check(identity, passed, detail):
    return {"id": identity, "passed": bool(passed), "detail": detail}


def main(grade, argument):
    checks = grade(Path(argument))
    passed = bool(checks) and all(item["passed"] for item in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    return 0 if passed else 1
