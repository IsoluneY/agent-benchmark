import copy
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CORRECTIONS = [("N-01", "1800"), ("N-02", "1200"), ("N-03", "28800")]
HEADERS = {
    "sessions.csv": ["session_id", "account_id", "start_utc", "end_utc", "touch_count", "attributed_channel", "billing_day"],
    "account_summary.csv": ["account_id", "session_count", "event_count"],
}


def default_rules():
    return {
        "gap_seconds": 1800,
        "gap_inclusive": True,
        "attribution": "last_touch",
        "attribution_tiebreak": "event_id_max",
        "filters": {"bot_flag": "1", "staff_prefix": "EMP-T", "user_tag_suffix": "_test"},
        "billing_day_offset_seconds": 28800,
        "billing_day_anchor": "first_event",
        "zero_session_accounts": True,
        "timestamp_formats": ["YYYY-MM-DDTHH:MM:SSZ", "YYYY-MM-DDTHH:MM:SS+08:00"],
    }


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_epoch(text, formats):
    if text.endswith("Z"):
        if "YYYY-MM-DDTHH:MM:SSZ" not in formats:
            raise ValueError("Z timestamp disabled by DSL")
    elif text.endswith("+08:00"):
        if "YYYY-MM-DDTHH:MM:SS+08:00" not in formats:
            raise ValueError("+08:00 timestamp disabled by DSL")
    else:
        raise ValueError(f"unsupported timestamp: {text}")
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


def utc_text(epoch):
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def evaluate(rules, inputs):
    inputs = Path(inputs)
    accounts = load_csv(inputs / "accounts.csv")
    owners = {a["account_id"]: a["owner_staff"] for a in accounts}
    events = {a["account_id"]: [] for a in accounts}
    for row in load_csv(inputs / "events.csv"):
        account = row["account_id"]
        if owners.get(account, "").startswith(rules["filters"]["staff_prefix"]):
            continue
        if row["is_bot"] == rules["filters"]["bot_flag"] or row["user_tag"].endswith(rules["filters"]["user_tag_suffix"]):
            continue
        if account not in events:
            raise ValueError(f"unknown account {account}")
        events[account].append({"event_id": row["event_id"], "epoch": parse_epoch(row["ts"], rules["timestamp_formats"]), "channel": row["channel"]})

    sessions, account_summary = [], []
    for account in sorted(owners):
        if owners[account].startswith(rules["filters"]["staff_prefix"]):
            continue
        ordered = sorted(events[account], key=lambda e: (e["epoch"], e["event_id"]))
        groups = []
        for event in ordered:
            difference = event["epoch"] - groups[-1][-1]["epoch"] if groups else None
            same_session = groups and (difference <= rules["gap_seconds"] if rules["gap_inclusive"] else difference < rules["gap_seconds"])
            if same_session:
                groups[-1].append(event)
            else:
                groups.append([event])
        if groups or rules["zero_session_accounts"]:
            account_summary.append({"account_id": account, "session_count": len(groups), "event_count": sum(len(g) for g in groups)})
        for index, group in enumerate(groups, 1):
            first, last = group[0], group[-1]
            day = datetime.fromtimestamp(first["epoch"] + rules["billing_day_offset_seconds"], tz=timezone.utc).date().isoformat()
            sessions.append({"session_id": f"{account}-S{index:03d}", "account_id": account,
                             "start_utc": utc_text(first["epoch"]), "end_utc": utc_text(last["epoch"]),
                             "touch_count": len(group), "attributed_channel": last["channel"], "billing_day": day})
    summary = {"session_count": len(sessions), "account_count": len(account_summary),
               "total_events": sum(r["touch_count"] for r in sessions),
               "max_session_events": max((r["touch_count"] for r in sessions), default=0)}
    return {"csv": {"sessions.csv": sessions, "account_summary.csv": account_summary}, "json": {"summary.json": summary}}


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def solve(workspace, dsl_override=None):
    workspace = Path(workspace)
    rules = copy.deepcopy(default_rules() if dsl_override is None else dsl_override)
    artifacts = evaluate(rules, workspace / "inputs")
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in artifacts["csv"].items():
        write_csv(out / name, HEADERS[name], rows)
    for name, value in artifacts["json"].items():
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "session_rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out / "corrections.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["ref_id", "corrected_value"])
        writer.writerows(CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
