import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

SESSION_GAP_SEC = 1800
UTC_OFFSET_SEC = 28800
CORRECTIONS = [("N-01", "1800"), ("N-02", "1200"), ("N-03", "28800")]


def parse_epoch(ts):
    return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp())


def fmt_utc(epoch):
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def solve(workspace, attribution_mode="last", gap_sec=SESSION_GAP_SEC, offset_sec=UTC_OFFSET_SEC):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    with (inputs / "accounts.csv").open(encoding="utf-8-sig", newline="") as f:
        accounts = list(csv.DictReader(f))
    owner_of = {a["account_id"]: a["owner_staff"] for a in accounts}

    events_by_acc = defaultdict(list)
    with (inputs / "events.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            acc = row["account_id"]
            owner = owner_of.get(acc, "")
            if owner.startswith("EMP-T"):
                continue
            if row["is_bot"] == "1":
                continue
            if row["user_tag"].endswith("_test"):
                continue
            events_by_acc[acc].append({
                "event_id": row["event_id"],
                "epoch": parse_epoch(row["ts"]),
                "channel": row["channel"],
            })

    sessions_rows = []
    account_rows = []
    for acc in sorted(owner_of):
        if owner_of[acc].startswith("EMP-T"):
            continue
        evs = sorted(events_by_acc.get(acc, []), key=lambda e: (e["epoch"], e["event_id"]))
        groups = []
        for ev in evs:
            if not groups or ev["epoch"] - groups[-1][-1]["epoch"] > gap_sec:
                groups.append([ev])
            else:
                groups[-1].append(ev)
        for idx, grp in enumerate(groups, start=1):
            sid = f"{acc}-S{idx:03d}"
            start_ep = grp[0]["epoch"]
            end_ep = grp[-1]["epoch"]
            touch = len(grp)
            if attribution_mode == "first":
                channel = grp[0]["channel"]
            else:
                channel = grp[-1]["channel"]
            billing_day = datetime.fromtimestamp(start_ep + offset_sec, tz=timezone.utc).strftime("%Y-%m-%d")
            sessions_rows.append([sid, acc, fmt_utc(start_ep), fmt_utc(end_ep), touch, channel, billing_day])
        event_count = sum(len(g) for g in groups)
        account_rows.append([acc, len(groups), event_count])

    write_csv(out / "sessions.csv",
              ["session_id", "account_id", "start_utc", "end_utc", "touch_count", "attributed_channel", "billing_day"],
              sessions_rows)
    write_csv(out / "account_summary.csv", ["account_id", "session_count", "event_count"], account_rows)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)

    summary = {
        "session_count": len(sessions_rows),
        "account_count": len(account_rows),
        "total_events": sum(r[4] for r in sessions_rows),
        "max_session_events": max((r[4] for r in sessions_rows), default=0),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
