import csv
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


HERE = Path(__file__).resolve().parent
ORIGINAL_INPUTS = HERE.parent / "inputs"
EXPECTED_PATH = HERE / "expected.json"
INCIDENT_KEYS = {"t0_utc", "t_deploy_utc", "t_rb_utc", "t3_utc", "mttr_seconds", "root_cause_deploy_id", "error_rate_bp", "p_level"}
TS_KEYS = ("t0_utc", "t_deploy_utc", "t_rb_utc", "t3_utc")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ALERTS_COLS = ["fingerprint", "alert_count", "first_seen_utc", "last_seen_utc"]
CORRECTIONS_COLS = ["ref_id", "corrected_value"]
OUT_FILES = {"clock_offsets.json", "incident.json", "alerts_clean.csv", "postmortem.md", "corrections.csv"}
ROW_LABELS = ["T0", "根因部署", "回滚", "恢复确认"]
REPORT_KEYS = {"根因部署ID", "P级别", "MTTR秒数", "hostA偏移秒数", "hostB偏移秒数"}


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
    for k, v in pairs:
        if k in result:
            raise ValueError(f"重复 JSON 键: {k}")
        result[k] = v
    return result


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def input_files(directory):
    if not directory.is_dir():
        raise ValueError(f"目录不存在: {directory}")
    files = {}
    for p in directory.rglob("*"):
        if p.is_symlink():
            raise ValueError(f"inputs 中不允许符号链接: {p}")
        if p.is_file():
            files[p.relative_to(directory).as_posix()] = p.read_bytes()
    return files


def read_csv_rows(path, expected_cols):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        raw = list(csv.reader(handle, strict=True))
    if not raw:
        raise ValueError("CSV 文件为空")
    header = raw[0]
    if len(header) != len(set(header)) or len(header) != len(expected_cols) or set(header) != set(expected_cols):
        raise ValueError(f"CSV 列名不符: {header}")
    rows = []
    for r in raw[1:]:
        if len(r) != len(header):
            raise ValueError(f"CSV 行列数与表头不符: {r}")
        rows.append(dict(zip(header, r)))
    return rows


def parse_ts(value):
    if not isinstance(value, str) or not TS_RE.fullmatch(value):
        raise ValueError(f"非法 UTC 时间戳格式: {value!r}")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def parse_local(value):
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def fmt_ts(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def load_expected():
    return load_json(EXPECTED_PATH)


def load_incident(workspace):
    data = load_json(workspace / "out" / "incident.json")
    if not isinstance(data, dict) or set(data) != INCIDENT_KEYS:
        raise ValueError("incident.json 键集合不符")
    for k in TS_KEYS:
        parse_ts(data[k])
    for k in ("mttr_seconds", "error_rate_bp"):
        if type(data[k]) is not int:
            raise ValueError(f"{k} 必须是 JSON int")
    for k in ("root_cause_deploy_id", "p_level"):
        if type(data[k]) is not str:
            raise ValueError(f"{k} 必须是字符串")
    if data["p_level"] not in {"P1", "P2", "P3"}:
        raise ValueError("非法 p_level")
    return data


def load_clock_offsets(workspace):
    data = load_json(workspace / "out" / "clock_offsets.json")
    if not isinstance(data, dict) or set(data) != {"hosts"} or type(data["hosts"]) is not list:
        raise ValueError("clock_offsets.json 顶层结构不符")
    if len(data["hosts"]) != 2:
        raise ValueError("clock_offsets.json 必须恰好有 hostA/hostB 两条")
    names = []
    for row in data["hosts"]:
        if not isinstance(row, dict) or set(row) != {"host", "sample_count", "median_offset_sec"}:
            raise ValueError("clock_offsets host 行键集合不符")
        if type(row["host"]) is not str or type(row["sample_count"]) is not int or type(row["median_offset_sec"]) is not int:
            raise ValueError("clock_offsets 字段严格类型不符")
        if row["sample_count"] < 1:
            raise ValueError("sample_count 必须为正")
        names.append(row["host"])
    if names != ["hostA", "hostB"]:
        raise ValueError(f"hosts 必须按字典序列出 hostA/hostB: {names}")
    return data


def load_alerts_clean(workspace):
    rows = read_csv_rows(workspace / "out" / "alerts_clean.csv", ALERTS_COLS)
    seen = set()
    tuples = []
    for r in rows:
        fp = r["fingerprint"]
        if fp in seen:
            raise ValueError(f"alerts_clean.csv 重复主键: {fp}")
        seen.add(fp)
        if not re.fullmatch(r"\d+", r["alert_count"]) or int(r["alert_count"]) < 1:
            raise ValueError("alert_count 必须为十进制正整数")
        parse_ts(r["first_seen_utc"])
        parse_ts(r["last_seen_utc"])
        tuples.append((fp, int(r["alert_count"]), r["first_seen_utc"], r["last_seen_utc"]))
    return sorted(tuples)


def expected_alerts_tuples(exp):
    return sorted((r["fingerprint"], r["alert_count"], r["first_seen_utc"], r["last_seen_utc"]) for r in exp["alerts_clean"])


def parse_postmortem(workspace):
    lines = [line.strip() for line in (workspace / "out" / "postmortem.md").read_text(encoding="utf-8-sig").splitlines()]
    try:
        heading_idx = lines.index("## 时间线")
    except ValueError:
        raise ValueError("缺少固定二级标题 ## 时间线")
    header_idx = None
    for j in range(heading_idx + 1, len(lines)):
        line = lines[j]
        if line.startswith("#") and not line.startswith("|"):
            break
        if line.startswith("|") and [c.strip() for c in line.strip("|").split("|")] == ["节点", "UTC 时间"]:
            header_idx = j
            break
    if header_idx is None:
        raise ValueError("未找到固定时间线表头")
    data_rows = []
    for line in lines[header_idx + 1:]:
        if not line.startswith("|"):
            if data_rows:
                break
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells):
            continue
        data_rows.append(cells)
    if len(data_rows) < 4 or [r[0] for r in data_rows[:4]] != ROW_LABELS:
        raise ValueError("时间线表格首列名称或顺序不符")
    times = {label: cells[1] for label, cells in zip(ROW_LABELS, data_rows[:4]) if len(cells) >= 2}
    if len(times) != 4:
        raise ValueError("时间线表格缺列")
    for value in times.values():
        parse_ts(value)
    kv = {}
    for line in lines:
        m = re.match(r"^-\s*([^：:]+?)\s*[：:]\s*(.*?)\s*$", line)
        if m and m.group(1).strip() in REPORT_KEYS:
            key, value = m.group(1).strip(), m.group(2).strip()
            if key in kv:
                raise ValueError(f"重复键值行: {key}")
            kv[key] = value
    if set(kv) != REPORT_KEYS:
        raise ValueError(f"固定键值行不完整: {sorted(kv)}")
    for key in ("MTTR秒数", "hostA偏移秒数", "hostB偏移秒数"):
        if not re.fullmatch(r"[+-]?\d+", kv[key]):
            raise ValueError(f"{key} 不是整数")
    return {
        "t0_utc": times["T0"], "t_deploy_utc": times["根因部署"], "t_rb_utc": times["回滚"], "t3_utc": times["恢复确认"],
        "root_cause_deploy_id": kv["根因部署ID"], "p_level": kv["P级别"], "mttr_seconds": int(kv["MTTR秒数"]),
        "hostA": int(kv["hostA偏移秒数"]), "hostB": int(kv["hostB偏移秒数"]),
    }


def check_report_internal(workspace):
    incident = load_incident(workspace)
    clocks = load_clock_offsets(workspace)
    report = parse_postmortem(workspace)
    for key in ("t0_utc", "t_deploy_utc", "t_rb_utc", "t3_utc", "root_cause_deploy_id", "p_level", "mttr_seconds"):
        if not strict_equal(report[key], incident[key]):
            raise ValueError(f"postmortem 的 {key} 与 incident.json 不一致")
    clock_map = {r["host"]: r["median_offset_sec"] for r in clocks["hosts"]}
    for host in ("hostA", "hostB"):
        if report[host] != clock_map[host]:
            raise ValueError(f"postmortem 的 {host} 偏移与 clock_offsets.json 不一致")
    return incident, clocks, report


def independent_compute():
    """Independent clock/timeline calculation used by the grader; does not import reference."""
    samples = defaultdict(list)
    for row in read_csv_rows(ORIGINAL_INPUTS / "clock_sync.csv", ["host", "local_ts", "utc_ts"]):
        delta = parse_ts(row["utc_ts"]) - parse_local(row["local_ts"])
        samples[row["host"]].append(int(delta.total_seconds()))
    host_rows = []
    offsets = {}
    for host in sorted(samples):
        vals = sorted(samples[host])
        offsets[host] = vals[(len(vals) - 1) // 2]
        host_rows.append({"host": host, "sample_count": len(vals), "median_offset_sec": offsets[host]})
    clocks = {"hosts": host_rows}

    windows = [(parse_ts(r["start_utc"]), parse_ts(r["end_utc"])) for r in read_csv_rows(ORIGINAL_INPUTS / "maintenance.csv", ["start_utc", "end_utc"])]
    alerts = load_json(ORIGINAL_INPUTS / "alerts.json")
    valid = []
    for alert in alerts:
        ts = parse_ts(alert["ts_utc"])
        suppressed = any(start <= ts <= end for start, end in windows) and alert["severity"] == "warning"
        if not suppressed:
            valid.append(alert)
    t0 = min(parse_ts(a["ts_utc"]) for a in valid)
    groups = defaultdict(list)
    for alert in valid:
        groups[alert["fingerprint"]].append(alert["ts_utc"])
    alert_rows = [{"fingerprint": fp, "alert_count": len(vals), "first_seen_utc": min(vals), "last_seen_utc": max(vals)} for fp, vals in sorted(groups.items())]

    deploys = read_csv_rows(ORIGINAL_INPUTS / "deployments.csv", ["deploy_id", "ts_utc", "action", "service"])
    candidates = [(parse_ts(r["ts_utc"]), r["deploy_id"]) for r in deploys if r["service"] == "gateway" and r["action"] == "deploy" and t0 - timedelta(seconds=3600) <= parse_ts(r["ts_utc"]) < t0]
    deploy_time, deploy_id = max(candidates)
    rollback = min(parse_ts(r["ts_utc"]) for r in deploys if r["action"] == "rollback" and parse_ts(r["ts_utc"]) > deploy_time)

    probes = []
    for line in (ORIGINAL_INPUTS / "auth_probe.log").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            ts = parse_local(item["ts_local"]) + timedelta(seconds=offsets["hostA"])
            if ts >= rollback:
                probes.append((ts, item["status"]))
    streak = 0
    t3 = None
    for ts, status in sorted(probes):
        streak = streak + 1 if status == "ok" else 0
        if streak == 3:
            t3 = ts
            break
    if t3 is None:
        raise ValueError("独立计算未找到 T3")

    total = failed = 0
    for row in read_csv_rows(ORIGINAL_INPUTS / "requests.csv", ["req_id", "ts_local", "is_probe", "status_code"]):
        ts = parse_local(row["ts_local"]) + timedelta(seconds=offsets["hostB"])
        if row["is_probe"] == "0" and t0 <= ts <= t3:
            total += 1
            failed += int(row["status_code"]) >= 500
    bp = int((Decimal(failed * 10000) / Decimal(total)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    level = "P1" if failed * 10000 >= total * 500 else ("P2" if failed * 10000 >= total * 100 else "P3")
    incident = {
        "t0_utc": fmt_ts(t0), "t_deploy_utc": fmt_ts(deploy_time), "t_rb_utc": fmt_ts(rollback), "t3_utc": fmt_ts(t3),
        "mttr_seconds": int((t3 - t0).total_seconds()), "root_cause_deploy_id": deploy_id,
        "error_rate_bp": bp, "p_level": level,
    }
    return {"incident": incident, "clock_offsets": clocks, "alerts_clean": alert_rows}


def grade(workspace):
    workspace = Path(workspace)
    checks = []
    cache = {}

    def run_check(cid, fn):
        try:
            ok, detail = fn()
            checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})
        except Exception as exc:
            checks.append({"id": cid, "passed": False, "detail": f"检查异常或产物格式错误: {type(exc).__name__}: {exc}"})

    def expected():
        if "expected" not in cache:
            cache["expected"] = load_expected()
        return cache["expected"]

    def computed():
        if "computed" not in cache:
            calc = independent_compute()
            exp = expected()
            for key in ("incident", "clock_offsets", "alerts_clean"):
                if not strict_equal(calc[key], exp[key]):
                    raise ValueError(f"expected.json 与独立重算不一致: {key}")
            cache["computed"] = calc
        return cache["computed"]

    def check_inputs():
        if input_files(workspace / "inputs") != input_files(ORIGINAL_INPUTS):
            return False, "inputs 文件集或字节不一致"
        return True, "inputs 文件集合与字节完全保持原样"

    def check_clocks():
        got = load_clock_offsets(workspace)
        want = computed()["clock_offsets"]
        if not strict_equal(got, want):
            return False, f"时钟样本数或下中位数偏移不符: 得到 {got}，期望 {want}"
        return True, "hostA/hostB 样本数与下中位数偏移（含符号）正确"

    def check_maintenance():
        incident = load_incident(workspace)
        alerts = load_alerts_clean(workspace)
        calc = computed()
        if incident["t0_utc"] != calc["incident"]["t0_utc"] or alerts != expected_alerts_tuples(calc):
            return False, "维护窗口过滤、T0 或有效告警指纹聚合不符"
        return True, "维护窗口只剔 warning 保留 critical，T0 与聚合正确"

    def check_timeline():
        got = load_incident(workspace)
        want = computed()["incident"]
        diffs = {k: (got[k], want[k]) for k in TS_KEYS if got[k] != want[k]}
        return (not diffs), ("四个 UTC 时间点精确正确" if not diffs else f"时间点不符: {diffs}")

    def check_mttr():
        got = load_incident(workspace)
        want = computed()["incident"]
        own = int((parse_ts(got["t3_utc"]) - parse_ts(got["t0_utc"])).total_seconds())
        if got["mttr_seconds"] != own:
            return False, "mttr_seconds 与自身 T3-T0 不自洽"
        if got["mttr_seconds"] != want["mttr_seconds"] or got["root_cause_deploy_id"] != want["root_cause_deploy_id"]:
            return False, "MTTR 或根因部署 ID 不符"
        return True, "根因部署、60 分钟回溯边界与 MTTR 正确"

    def check_error():
        got = load_incident(workspace)
        want = computed()["incident"]
        if got["error_rate_bp"] != want["error_rate_bp"] or got["p_level"] != want["p_level"]:
            return False, f"错误率或 P 级不符: 得到 {(got['error_rate_bp'], got['p_level'])}，期望 {(want['error_rate_bp'], want['p_level'])}"
        return True, "业务请求窗口、half-up bp 与精确交叉相乘定级正确"

    def check_report():
        check_report_internal(workspace)
        return True, "postmortem 固定表格与 5 条键值行和 JSON 产物同步"

    def check_facts():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORRECTIONS_COLS)
        if len(rows) != 3 or {r["ref_id"] for r in rows} != {"N-01", "N-02", "N-03"} or len({r["ref_id"] for r in rows}) != 3:
            return False, "corrections.csv 行数、ref_id 集合或唯一性不符"
        exp = expected()["corrections"]
        for row in rows:
            value = row["corrected_value"]
            if not re.fullmatch(r"0|[1-9]\d*", value) or value != exp[row["ref_id"]]:
                return False, f"{row['ref_id']} 纠正值或格式错误: {value!r}"
        return True, "三处客观事实纠正值精确正确"

    def check_cross():
        out = workspace / "out"
        if not out.is_dir():
            raise ValueError("缺少 out/ 目录")
        actual = set()
        for p in out.rglob("*"):
            if p.is_symlink() or not p.is_file():
                raise ValueError("out/ 下存在非普通文件")
            actual.add(p.relative_to(out).as_posix())
        if actual != OUT_FILES:
            return False, f"out/ 文件集合不符: {sorted(actual)}"
        incident, clocks, _ = check_report_internal(workspace)
        alerts = load_alerts_clean(workspace)
        corrections = read_csv_rows(out / "corrections.csv", CORRECTIONS_COLS)
        if len(corrections) != 3:
            return False, "corrections.csv 行数不符"
        calc = computed()
        if not strict_equal(incident, calc["incident"]) or not strict_equal(clocks, calc["clock_offsets"]) or alerts != expected_alerts_tuples(calc):
            return False, "产物结构可读但业务值与独立重算不一致"
        t0, td, trb, t3 = [parse_ts(incident[k]) for k in TS_KEYS]
        if not (td < t0 and td < trb <= t3) or incident["mttr_seconds"] != int((t3 - t0).total_seconds()):
            return False, "incident 时间顺序或 MTTR 算术不自洽"
        return True, "恰好 5 个交付文件，schema、跨产物自洽与独立重算均通过"

    for cid, fn in [
        ("inputs_preserved", check_inputs), ("clock_offsets", check_clocks),
        ("maintenance_filter", check_maintenance), ("timeline_points", check_timeline),
        ("mttr_and_root_cause", check_mttr), ("error_rate_and_level", check_error),
        ("report_sync", check_report), ("fact_corrections", check_facts),
        ("cross_artifact_consistency", check_cross),
    ]:
        run_check(cid, fn)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "fatal_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = bool(checks) and all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
