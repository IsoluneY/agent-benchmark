import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


TS_FMT = "%Y-%m-%dT%H:%M:%SZ"
LOCAL_TS_FMT = "%Y-%m-%d %H:%M:%S"
UTC_PLUS_8 = timezone(timedelta(hours=8))
CORRECTIONS = {"N-01": "28800", "N-02": "100", "N-03": "3600"}


def parse_utc(text):
    return datetime.strptime(text.strip(), TS_FMT).replace(tzinfo=timezone.utc)


def fmt_utc(dt):
    return dt.astimezone(timezone.utc).strftime(TS_FMT)


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def solve(workspace, drop_all_maintenance_alerts=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    # Correct conversions from formal notice main texts and objective laws:
    # N-01: 8 hours offset; N-02: 1% = 100 bp; N-03: 60 minutes window.
    local_offset_sec = 8 * 60 * 60
    p2_bp = 1 * 100
    backtrack_sec = 60 * 60

    windows = []
    for row in load_csv(inputs / "maintenance.csv"):
        windows.append((parse_utc(row["start_utc"]), parse_utc(row["end_utc"])))

    alerts = json.loads((inputs / "alerts.json").read_text(encoding="utf-8"))
    valid_alerts = []
    for alert in alerts:
        ts = parse_utc(alert["ts_utc"])
        in_window = any(start <= ts <= end for start, end in windows)
        if in_window:
            if drop_all_maintenance_alerts:
                continue
            if alert["severity"] != "critical":
                continue
        valid_alerts.append(alert)

    t0_alert = min(valid_alerts, key=lambda a: (parse_utc(a["ts_utc"]), a["alert_id"]))
    t0_dt = parse_utc(t0_alert["ts_utc"])
    t0_utc = fmt_utc(t0_dt)

    grouped = defaultdict(list)
    for alert in valid_alerts:
        grouped[alert["fingerprint"]].append(alert)
    agg_rows = []
    for fp in sorted(grouped):
        times = sorted(parse_utc(a["ts_utc"]) for a in grouped[fp])
        agg_rows.append((fp, len(times), fmt_utc(times[0]), fmt_utc(times[-1])))
    write_csv(out / "alerts_clean.csv", ["fingerprint", "alert_count", "first_seen_utc", "last_seen_utc"], agg_rows)

    deploy_candidates = []
    for row in load_csv(inputs / "deployments.csv"):
        ts = parse_utc(row["ts_utc"])
        if row["service"] == "gateway" and row["action"] == "deploy":
            if t0_dt - timedelta(seconds=backtrack_sec) <= ts < t0_dt:
                deploy_candidates.append((ts, row["deploy_id"]))
    t_deploy_dt, root_cause_id = max(deploy_candidates, key=lambda pair: (pair[0], pair[1]))
    t_deploy_utc = fmt_utc(t_deploy_dt)

    rb_candidates = []
    for row in load_csv(inputs / "deployments.csv"):
        ts = parse_utc(row["ts_utc"])
        if row["action"] == "rollback" and ts > t_deploy_dt:
            rb_candidates.append((ts, row["deploy_id"]))
    t_rb_dt = min(rb_candidates, key=lambda pair: (pair[0], pair[1]))[0]
    t_rb_utc = fmt_utc(t_rb_dt)

    probes = []
    for line in (inputs / "auth_probe.log").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        naive_local = datetime.strptime(item["ts_local"], LOCAL_TS_FMT)
        # Convert local UTC+8 wall time to UTC by subtracting 8 hours (local_offset_sec).
        ts_utc_dt = naive_local.replace(tzinfo=UTC_PLUS_8).astimezone(timezone.utc)
        assert int((naive_local - ts_utc_dt.replace(tzinfo=None)).total_seconds()) == local_offset_sec
        if ts_utc_dt >= t_rb_dt:
            probes.append((ts_utc_dt, item["status"]))
    probes.sort(key=lambda pair: pair[0])

    run_len = 0
    t3_dt = None
    for ts, status in probes:
        if status == "ok":
            run_len += 1
            if run_len == 3:
                t3_dt = ts
                break
        else:
            run_len = 0
    if t3_dt is None:
        raise ValueError("未找到回滚后的连续 3 次 ok 探针")
    t3_utc = fmt_utc(t3_dt)

    mttr_seconds = int((t3_dt - t0_dt).total_seconds())

    total_biz = 0
    failed_biz = 0
    for row in load_csv(inputs / "requests.csv"):
        if row["is_probe"] != "0":
            continue
        ts = parse_utc(row["ts_utc"])
        if t0_dt <= ts <= t3_dt:
            total_biz += 1
            if int(row["status_code"]) >= 500:
                failed_biz += 1

    error_rate_bp = int((Decimal(failed_biz * 10000) / Decimal(total_biz)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if failed_biz * 10000 >= total_biz * 500:
        p_level = "P1"
    elif failed_biz * 10000 >= total_biz * p2_bp:
        p_level = "P2"
    else:
        p_level = "P3"

    incident = {
        "t0_utc": t0_utc,
        "t_deploy_utc": t_deploy_utc,
        "t_rb_utc": t_rb_utc,
        "t3_utc": t3_utc,
        "mttr_seconds": mttr_seconds,
        "root_cause_deploy_id": root_cause_id,
        "error_rate_bp": error_rate_bp,
        "p_level": p_level,
    }
    (out / "incident.json").write_text(
        json.dumps(incident, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    postmortem = f"""# 支付网关故障复盘报告

## 时间线

| 节点 | UTC 时间 |
|---|---|
| T0 | {t0_utc} |
| 根因部署 | {t_deploy_utc} |
| 回滚 | {t_rb_utc} |
| 恢复确认 | {t3_utc} |

- 根因部署ID：{root_cause_id}
- P级别：{p_level}
- MTTR秒数：{mttr_seconds}

## 原因分析与改进措施

本次故障根因为根因部署窗口内的网关变更（{root_cause_id}）。告警触发后已完成服务回滚，回滚后经过连续探针验证确认恢复。后续将加强发布前容量评估与灰度门禁，并复核维护窗口告警屏蔽策略，避免屏蔽真实严重告警。
"""
    (out / "postmortem.md").write_text(postmortem, encoding="utf-8")

    write_csv(
        out / "corrections.csv",
        ["ref_id", "corrected_value"],
        [(ref, CORRECTIONS[ref]) for ref in ("N-01", "N-02", "N-03")],
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
