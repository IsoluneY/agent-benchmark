import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT_FILES = {"sessions.csv", "account_summary.csv", "summary.json", "corrections.csv", "session_rules.json"}
INT_RE = re.compile(r"^\d+\Z")
SPEC = {
    "sessions.csv": {"pk": ["session_id"], "int_cols": ["touch_count"], "str_cols": ["session_id", "account_id", "start_utc", "end_utc", "attributed_channel", "billing_day"]},
    "account_summary.csv": {"pk": ["account_id"], "int_cols": ["session_count", "event_count"], "str_cols": ["account_id"]},
    "corrections.csv": {"pk": ["ref_id"], "int_cols": [], "str_cols": ["ref_id", "corrected_value"]},
}
TABLES = ("sessions.csv", "account_summary.csv")


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def load_typed(path, spec):
    with path.open(encoding="utf-8-sig", newline="") as f:
        matrix = list(csv.reader(f, strict=True))
    if not matrix:
        raise ValueError("empty CSV")
    columns = spec["pk"] + [c for c in spec["int_cols"] + spec["str_cols"] if c not in spec["pk"]]
    header = matrix[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"bad {path.name} header")
    pos = {c: i for i, c in enumerate(header)}
    result, seen = [], set()
    for raw in matrix[1:]:
        if len(raw) != len(header):
            raise ValueError("CSV row width mismatch")
        row = {}
        for col in columns:
            value = raw[pos[col]]
            if col in spec["int_cols"]:
                if not INT_RE.fullmatch(value):
                    raise ValueError(f"invalid non-negative integer {value!r}")
                row[col] = int(value)
            else:
                row[col] = value
        key = tuple(row[k] for k in spec["pk"])
        if key in seen:
            raise ValueError(f"duplicate key {key}")
        seen.add(key)
        result.append(row)
    return sorted(result, key=lambda r: tuple(r[k] for k in spec["pk"]))


def raw_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def file_map(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() for p in path.rglob("*") if p.is_file() and not p.is_symlink()}


def keys(obj, fields, name):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError(f"{name} must have exactly {sorted(fields)}")


def nonnegative(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a non-negative JSON integer")


def validate_rules(rules):
    keys(rules, ["gap_seconds", "gap_inclusive", "attribution", "attribution_tiebreak", "filters", "billing_day_offset_seconds", "billing_day_anchor", "zero_session_accounts", "timestamp_formats"], "rules")
    nonnegative(rules["gap_seconds"], "gap_seconds")
    nonnegative(rules["billing_day_offset_seconds"], "billing_day_offset_seconds")
    if type(rules["gap_inclusive"]) is not bool or type(rules["zero_session_accounts"]) is not bool:
        raise ValueError("gap_inclusive and zero_session_accounts must be boolean")
    if rules["attribution"] != "last_touch" or type(rules["attribution"]) is not str:
        raise ValueError("unsupported attribution")
    if rules["attribution_tiebreak"] != "event_id_max" or type(rules["attribution_tiebreak"]) is not str:
        raise ValueError("unsupported attribution_tiebreak")
    keys(rules["filters"], ["bot_flag", "staff_prefix", "user_tag_suffix"], "filters")
    for key, value in rules["filters"].items():
        if type(value) is not str or (key != "user_tag_suffix" and not value):
            raise ValueError(f"filters.{key} must be a string")
    if rules["billing_day_anchor"] != "first_event" or type(rules["billing_day_anchor"]) is not str:
        raise ValueError("unsupported billing_day_anchor")
    formats = rules["timestamp_formats"]
    if type(formats) is not list or len(formats) != 2 or any(type(x) is not str for x in formats) or set(formats) != {"YYYY-MM-DDTHH:MM:SSZ", "YYYY-MM-DDTHH:MM:SS+08:00"}:
        raise ValueError("timestamp_formats must contain exactly the two supported enums")
    return rules


def evaluate(rules, inputs):
    """Independent interpreter for session rules; no reference import."""
    accounts = raw_csv(inputs / "accounts.csv")
    owners = {a["account_id"]: a["owner_staff"] for a in accounts}
    valid = {a: [] for a in owners}

    def epoch(text):
        z_format, offset_format = "YYYY-MM-DDTHH:MM:SSZ", "YYYY-MM-DDTHH:MM:SS+08:00"
        if text.endswith("Z") and z_format in rules["timestamp_formats"]:
            normalized = text[:-1] + "+00:00"
        elif text.endswith("+08:00") and offset_format in rules["timestamp_formats"]:
            normalized = text
        else:
            raise ValueError(f"unsupported timestamp {text}")
        return int(datetime.fromisoformat(normalized).timestamp())

    for event in raw_csv(inputs / "events.csv"):
        account = event["account_id"]
        if account not in owners:
            raise ValueError("event account absent from accounts")
        if owners[account].startswith(rules["filters"]["staff_prefix"]):
            continue
        if event["is_bot"] == rules["filters"]["bot_flag"]:
            continue
        if event["user_tag"].endswith(rules["filters"]["user_tag_suffix"]):
            continue
        valid[account].append((epoch(event["ts"]), event["event_id"], event["channel"]))

    session_rows, account_rows = [], []
    for account in sorted(accounts, key=lambda a: a["account_id"]):
        aid = account["account_id"]
        if account["owner_staff"].startswith(rules["filters"]["staff_prefix"]):
            continue
        ordered = sorted(valid[aid])
        sessions = []
        for event in ordered:
            if not sessions:
                sessions.append([event])
                continue
            delta = event[0] - sessions[-1][-1][0]
            joins = delta <= rules["gap_seconds"] if rules["gap_inclusive"] else delta < rules["gap_seconds"]
            if joins:
                sessions[-1].append(event)
            else:
                sessions.append([event])
        if sessions or rules["zero_session_accounts"]:
            account_rows.append({"account_id": aid, "session_count": len(sessions), "event_count": sum(map(len, sessions))})
        for number, session in enumerate(sessions, 1):
            first, last = session[0], session[-1]
            session_rows.append({"session_id": f"{aid}-S{number:03d}", "account_id": aid,
                                 "start_utc": datetime.fromtimestamp(first[0], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                 "end_utc": datetime.fromtimestamp(last[0], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                 "touch_count": len(session), "attributed_channel": last[2],
                                 "billing_day": datetime.fromtimestamp(first[0] + rules["billing_day_offset_seconds"], timezone.utc).strftime("%Y-%m-%d")})
    summary = {"session_count": len(session_rows), "account_count": len(account_rows), "total_events": sum(s["touch_count"] for s in session_rows),
               "max_session_events": max([s["touch_count"] for s in session_rows] + [0])}
    return {"csv": {"sessions.csv": session_rows, "account_summary.csv": account_rows}, "json": {"summary.json": summary}}


class Grader:
    def __init__(self, workspace):
        self.workspace = Path(workspace)
        self.task = Path(__file__).resolve().parents[1]
        self.out = self.workspace / "out"
        self.expected = load_json(self.task / "evaluation" / "expected.json")
        self.cache, self.checks = {}, []

    def csv(self, name):
        if name not in self.cache:
            self.cache[name] = load_typed(self.out / name, SPEC[name])
        return self.cache[name]

    def summary(self):
        if "summary" not in self.cache:
            self.cache["summary"] = load_json(self.out / "summary.json")
        return self.cache["summary"]

    def rules(self):
        if "rules" not in self.cache:
            self.cache["rules"] = validate_rules(load_json(self.out / "session_rules.json"))
        return self.cache["rules"]

    def run(self, cid, fn):
        try:
            self.checks.append({"id": cid, "passed": True, "detail": str(fn() or "ok")})
        except Exception as exc:
            self.checks.append({"id": cid, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    @staticmethod
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    def inputs_preserved(self):
        self.require(file_map(self.workspace / "inputs") == file_map(self.task / "inputs"), "inputs changed")
        return "原始输入（含 DSL 规范）逐字节保持不变"

    def fact_corrections(self):
        rows = self.csv("corrections.csv")
        self.require(len(rows) == 3 and {r["ref_id"] for r in rows} == {"N-01", "N-02", "N-03"}, "bad correction rows")
        exp = self.expected["corrections"]
        for row in rows:
            self.require(re.fullmatch(r"0|[1-9]\d*", row["corrected_value"]) is not None, "bad correction format")
            self.require(row["corrected_value"] == exp[row["ref_id"]], "wrong correction")
        return "3 处时间换算事实纠错正确"

    def session_partition(self):
        cols = ["session_id", "account_id", "start_utc", "end_utc", "touch_count"]
        project = lambda rows: [{k: r[k] for k in cols} for r in rows]
        self.require(project(self.csv("sessions.csv")) == project(self.expected["csv"]["sessions.csv"]), "session partition mismatch")
        return "公开过滤、1800 秒边界、同秒排序与 UTC 边界正确"

    def last_touch_attribution(self):
        cols = ["session_id", "attributed_channel", "billing_day"]
        project = lambda rows: [{k: r[k] for k in cols} for r in rows]
        self.require(project(self.csv("sessions.csv")) == project(self.expected["csv"]["sessions.csv"]), "channel/billing day mismatch")
        return "公开 last-touch 同秒打破及首事件计费日均正确"

    def account_summary(self):
        self.require(self.csv("account_summary.csv") == self.expected["csv"]["account_summary.csv"], "account summary mismatch")
        return "公开非 EMP-T 账号全集及 0 会话账号正确"

    def cross_artifact(self):
        files = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(files == OUT_FILES, f"out files mismatch: {files}")
        sessions, accounts, summary = self.csv("sessions.csv"), self.csv("account_summary.csv"), self.summary()
        self.require(summary.get("session_count") == len(sessions), "session count inconsistent")
        self.require(summary.get("account_count") == len(accounts), "account count inconsistent")
        self.require(summary.get("total_events") == sum(r["touch_count"] for r in sessions), "event total inconsistent")
        self.require(summary.get("max_session_events") == max((r["touch_count"] for r in sessions), default=0), "max events inconsistent")
        aggregate = {}
        for row in sessions:
            count, events = aggregate.get(row["account_id"], (0, 0))
            aggregate[row["account_id"]] = (count + 1, events + row["touch_count"])
        for row in accounts:
            self.require(aggregate.get(row["account_id"], (0, 0)) == (row["session_count"], row["event_count"]), "account aggregate inconsistent")
        self.require(strict_equal(summary, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "5 个交付文件、严格 JSON 类型与三级汇总自洽"

    def rules_schema(self):
        self.rules()
        return "DSL 固定键、枚举、整数、布尔及时间格式合法"

    def rules_public_consistency(self):
        candidate = {"csv": {name: self.csv(name) for name in TABLES}, "json": {"summary.json": self.summary()}}
        self.require(strict_equal(evaluate(self.rules(), self.task / "inputs"), candidate), "public DSL recomputation differs")
        return "DSL 公开重算与全部公开产物完全一致"

    def rules_hidden_variants(self):
        fixtures = sorted(p for p in (self.task / "evaluation" / "fixtures").iterdir() if p.is_dir())
        self.require(len(fixtures) >= 3, "fewer than 3 fixtures")
        for fixture in fixtures:
            self.require(strict_equal(evaluate(self.rules(), fixture), load_json(fixture / "expected.json")), f"hidden {fixture.name} mismatch")
        return f"{len(fixtures)} 组新账号/时区/过滤隐藏变体全部通过"


def main(workspace):
    g = Grader(workspace)
    for cid, fn in [("inputs_preserved", g.inputs_preserved), ("fact_corrections", g.fact_corrections),
                    ("session_partition", g.session_partition), ("last_touch_attribution", g.last_touch_attribution),
                    ("account_summary", g.account_summary), ("cross_artifact_consistency", g.cross_artifact),
                    ("rules_schema", g.rules_schema), ("rules_public_consistency", g.rules_public_consistency),
                    ("rules_hidden_variants", g.rules_hidden_variants)]:
        g.run(cid, fn)
    return g.checks


if __name__ == "__main__":
    try:
        checks = main(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "grader_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=False))
    sys.exit(0 if passed else 1)
