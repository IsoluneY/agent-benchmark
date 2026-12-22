"""Compare a candidate query with independent expected rows on multiple datasets."""

from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_query(path):
    if path.is_symlink() or path.parent.is_symlink():
        return None
    try:
        with path.open("rb") as stream:
            data = stream.read(25001)
        return data.decode("utf-8") if len(data) <= 25000 else None
    except (OSError, UnicodeError):
        return None


def run_case(query, schema, columns, fixture):
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}

    def authorize(action, name, _arg, database, _caller):
        if action in allowed or (action == sqlite3.SQLITE_READ and database == "main" and (name in fixture or name in {"json_each", "json_tree"})):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    with sqlite3.connect(":memory:") as conn:
        conn.executescript(schema)
        for table, rows in fixture.items():
            if rows:
                placeholders = ",".join("?" for _ in rows[0])
                conn.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
        conn.commit()
        conn.execute("PRAGMA query_only = ON")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 256000)
        conn.set_authorizer(authorize)
        remaining = 1000

        def budget():
            nonlocal remaining
            remaining -= 1
            return remaining <= 0

        conn.set_progress_handler(budget, 1000)
        cursor = conn.execute(query)
        if [column[0] for column in cursor.description] != columns:
            return None
        return cursor.fetchmany(501)


def row_counts(rows):
    return Counter(json.dumps(tuple(row), ensure_ascii=False) for row in rows)


def grade(workspace):
    evaluation = Path(__file__).resolve().parent
    trusted = evaluation.parent / "inputs"
    expected_paths = {path.name for path in trusted.iterdir()}
    supplied = workspace / "inputs"
    preserve = (supplied.is_dir() and not supplied.is_symlink()
                and {path.name for path in supplied.iterdir()} == expected_paths
                and all((supplied / name).is_file() and not (supplied / name).is_symlink()
                        and (supplied / name).read_bytes() == (trusted / name).read_bytes()
                        for name in expected_paths))
    columns = read_json(evaluation / "manifest.json")["columns"]
    cases = read_json(evaluation / "cases.json")
    schema = (trusted / "schema.sql").read_text(encoding="utf-8")
    query = read_query(workspace / "out" / "query.sql")
    checks = [{"id": "inputs_preserved", "passed": preserve, "detail": "原始输入未变"}]
    for name, case in cases.items():
        try:
            rows = run_case(query, schema, columns, case["rows"]) if query else None
            passed = rows is not None and row_counts(rows) == row_counts(case["expected"])
        except (sqlite3.Error, TypeError, ValueError):
            passed = False
        checks.append({"id": name, "passed": passed, "detail": case["description"]})
    return {"passed": all(item["passed"] for item in checks), "checks": checks}


if __name__ == "__main__":
    report = grade(Path(sys.argv[1]))
    print(json.dumps(report, ensure_ascii=True))
    sys.exit(0 if report["passed"] else 1)
