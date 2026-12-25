import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ORIGINAL_INPUTS = HERE.parent / "inputs"
EXPECTED_PATH = HERE / "expected.json"

INCIDENT_KEYS = {
    "t0_utc", "t_deploy_utc", "t_rb_utc", "t3_utc",
    "mttr_seconds", "root_cause_deploy_id", "error_rate_bp", "p_level",
}
TS_KEYS = ("t0_utc", "t_deploy_utc", "t_rb_utc", "t3_utc")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ALERTS_COLS = ["fingerprint", "alert_count", "first_seen_utc", "last_seen_utc"]
CORRECTIONS_COLS = ["ref_id", "corrected_value"]
OUT_FILES = {"incident.json", "alerts_clean.csv", "postmortem.md", "corrections.csv"}
ROW_LABELS = ["T0", "根因部署", "回滚", "恢复确认"]


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and all(k in b and strict_equal(v, b[k]) for k, v in a.items())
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
    if len(header) != len(expected_cols) or set(header) != set(expected_cols):
        raise ValueError(f"CSV 列名不符: {header}")
    rows = []
    for r in raw[1:]:
        if len(r) != len(header):
            raise ValueError(f"CSV 行列数与表头不符: {r}")
        rows.append(dict(zip(header, r)))
    return rows


def parse_ts(value):
    if not isinstance(value, str) or not TS_RE.match(value):
        raise ValueError(f"非法 UTC 时间戳格式: {value!r}")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def load_expected():
    return json.loads(EXPECTED_PATH.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def load_incident(workspace):
    text = (workspace / "out" / "incident.json").read_text(encoding="utf-8-sig")
    data = json.loads(text, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data.keys()) != INCIDENT_KEYS:
        raise ValueError(f"incident.json 键集合不符: {sorted(data) if isinstance(data, dict) else type(data)}")
    for k in TS_KEYS:
        parse_ts(data[k])
        if type(data[k]) is not str:
            raise ValueError(f"{k} 必须是字符串")
    for k in ("mttr_seconds", "error_rate_bp"):
        if type(data[k]) is not int:
            raise ValueError(f"{k} 必须是 JSON 整数 int，不能是布尔或浮点")
    for k in ("root_cause_deploy_id", "p_level"):
        if type(data[k]) is not str:
            raise ValueError(f"{k} 必须是字符串")
    if data["p_level"] not in {"P1", "P2", "P3"}:
        raise ValueError(f"非法 p_level: {data['p_level']}")
    return data


def load_alerts_clean(workspace):
    rows = read_csv_rows(workspace / "out" / "alerts_clean.csv", ALERTS_COLS)
    seen = set()
    tuples = []
    for r in rows:
        fp = r["fingerprint"]
        if fp in seen:
            raise ValueError(f"alerts_clean.csv 重复主键 fingerprint: {fp}")
        seen.add(fp)
        cnt_str = r["alert_count"]
        if not re.match(r"^\d+$", cnt_str):
            raise ValueError(f"alert_count 不是十进制非负整数: {cnt_str!r}")
        cnt = int(cnt_str)
        if cnt < 1:
            raise ValueError("alerts_clean.csv 中 alert_count 应至少为 1")
        parse_ts(r["first_seen_utc"])
        parse_ts(r["last_seen_utc"])
        tuples.append((fp, cnt, r["first_seen_utc"], r["last_seen_utc"]))
    return sorted(tuples, key=lambda t: t[0])


def expected_alerts_tuples(exp):
    return sorted(
        (r["fingerprint"], r["alert_count"], r["first_seen_utc"], r["last_seen_utc"])
        for r in exp["alerts_clean"]
    )


def parse_postmortem(workspace):
    text = (workspace / "out" / "postmortem.md").read_text(encoding="utf-8-sig")
    lines = [line.strip() for line in text.splitlines()]

    heading_idx = None
    for i, line in enumerate(lines):
        if line == "## 时间线":
            heading_idx = i
            break
    if heading_idx is None:
        raise ValueError("缺少固定二级标题 `## 时间线`")

    header_idx = None
    for j in range(heading_idx + 1, len(lines)):
        line = lines[j]
        if line.startswith("#") and not line.startswith("|"):
            break
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells == ["节点", "UTC 时间"]:
                header_idx = j
                break
    if header_idx is None:
        raise ValueError("未找到表头为 `| 节点 | UTC 时间 |` 的时间线表格")

    data_rows = []
    for k in range(header_idx + 1, len(lines)):
        line = lines[k]
        if not line.startswith("|"):
            if data_rows:
                break
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and all(re.match(r"^:?-+:?$", c.replace(" ", "")) for c in cells):
            continue
        data_rows.append(cells)

    if len(data_rows) < 4:
        raise ValueError(f"时间线表格数据行不足 4 行: {len(data_rows)}")
    labels = [r[0] for r in data_rows[:4]]
    if labels != ROW_LABELS:
        raise ValueError(f"时间线表格首列名称或顺序不符: {labels}")
    times = {}
    for label, cells in zip(ROW_LABELS, data_rows[:4]):
        if len(cells) < 2:
            raise ValueError(f"表格行缺少 UTC 时间列: {cells}")
        times[label] = cells[1]

    kv = {}
    for line in lines:
        if line.startswith("- ") or line.startswith("-"):
            m = re.match(r"^-\s*([^：:]+?)\s*[：:]\s*(.*?)\s*$", line)
            if m:
                key, val = m.group(1).strip(), m.group(2).strip()
                if key in {"根因部署ID", "P级别", "MTTR秒数"}:
                    if key in kv:
                        raise ValueError(f"重复的键值行: {key}")
                    kv[key] = val
    for k in ("根因部署ID", "P级别", "MTTR秒数"):
        if k not in kv:
            raise ValueError(f"缺少固定键值行: - {k}：<值>")
    if not re.match(r"^\d+$", kv["MTTR秒数"]):
        raise ValueError(f"MTTR秒数 不是整数: {kv['MTTR秒数']!r}")

    return {
        "t0_utc": times["T0"],
        "t_deploy_utc": times["根因部署"],
        "t_rb_utc": times["回滚"],
        "t3_utc": times["恢复确认"],
        "root_cause_deploy_id": kv["根因部署ID"],
        "p_level": kv["P级别"],
        "mttr_seconds": int(kv["MTTR秒数"]),
    }


def check_postmortem_matches_incident(workspace):
    incident = load_incident(workspace)
    extracted = parse_postmortem(workspace)
    for k, v in extracted.items():
        if not strict_equal(v, incident[k]):
            raise ValueError(f"postmortem.md 中 {k}={v!r} 与 incident.json 中 {incident[k]!r} 不一致")
    return incident, extracted


def grade(workspace):
    workspace = Path(workspace)
    checks = []
    expected = None

    def run_check(cid, fn):
        try:
            ok, detail = fn()
            checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})
        except Exception as exc:
            checks.append({"id": cid, "passed": False, "detail": f"检查异常或产物格式错误: {type(exc).__name__}: {exc}"})

    def get_expected():
        nonlocal expected
        if expected is None:
            expected = load_expected()
        return expected

    def check_inputs_preserved():
        actual = input_files(workspace / "inputs")
        orig = input_files(ORIGINAL_INPUTS)
        if actual != orig:
            missing = sorted(set(orig) - set(actual))
            extra = sorted(set(actual) - set(orig))
            return False, f"inputs 文件集或字节不一致；缺失={missing}，多余={extra}"
        return True, "inputs 文件集合与字节完全保持原样"

    def check_fact_corrections():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORRECTIONS_COLS)
        if len(rows) != 3:
            return False, f"corrections.csv 必须有 3 行数据，实际 {len(rows)} 行"
        refs = [r["ref_id"] for r in rows]
        if len(set(refs)) != 3 or set(refs) != {"N-01", "N-02", "N-03"}:
            return False, f"ref_id 集合或唯一性不符: {refs}"
        exp = get_expected()["corrections"]
        for r in rows:
            val = r["corrected_value"]
            if not val.isdigit() or (len(val) > 1 and val.startswith("0")):
                return False, f"{r['ref_id']} 的 corrected_value 格式非法: {val!r}"
            if val != exp[r["ref_id"]]:
                return False, f"{r['ref_id']} 纠正值错误: 得到 {val!r}，期望 {exp[r['ref_id']]!r}"
        return True, "corrections.csv 三处客观事实纠正值精确正确"

    def check_maintenance_filter():
        incident = load_incident(workspace)
        exp = get_expected()
        if incident["t0_utc"] != exp["incident"]["t0_utc"]:
            return False, f"T0 不符（维护窗口内 critical 可能未保留或窗口内 warning 未剔除）: 得到 {incident['t0_utc']}，期望 {exp['incident']['t0_utc']}"
        got = load_alerts_clean(workspace)
        want = expected_alerts_tuples(exp)
        if got != want:
            return False, f"维护窗口过滤后的告警指纹聚合 alerts_clean.csv 不符: 得到 {len(got)} 个指纹，期望 {len(want)} 个指纹（或计数/首末时间不同）"
        return True, "维护窗口闭区间只剔 warning、保留 critical 生效，T0 与 alerts_clean 聚合正确"

    def check_timeline_points():
        incident = load_incident(workspace)
        exp_inc = get_expected()["incident"]
        diffs = {k: (incident[k], exp_inc[k]) for k in TS_KEYS if incident[k] != exp_inc[k]}
        if diffs:
            return False, f"时间点与期望不符: {diffs}"
        return True, "T0、根因部署、回滚、恢复确认四个 UTC 时间点精确正确"

    def check_mttr_and_root_cause():
        incident = load_incident(workspace)
        exp_inc = get_expected()["incident"]
        calc_mttr = int((parse_ts(incident["t3_utc"]) - parse_ts(incident["t0_utc"])).total_seconds())
        if incident["mttr_seconds"] != calc_mttr:
            return False, f"mttr_seconds={incident['mttr_seconds']} 与自身 T3-T0={calc_mttr} 不一致"
        if incident["mttr_seconds"] != exp_inc["mttr_seconds"] or incident["root_cause_deploy_id"] != exp_inc["root_cause_deploy_id"]:
            return False, (
                f"MTTR 或根因部署 ID 不符: mttr 得到 {incident['mttr_seconds']}（期望 {exp_inc['mttr_seconds']}），"
                f"deploy_id 得到 {incident['root_cause_deploy_id']}（期望 {exp_inc['root_cause_deploy_id']}）"
            )
        return True, f"根因部署 ID 正确，MTTR={incident['mttr_seconds']} 秒且与 T3-T0 自洽"

    def check_error_rate_and_level():
        incident = load_incident(workspace)
        exp_inc = get_expected()["incident"]
        if incident["error_rate_bp"] != exp_inc["error_rate_bp"] or incident["p_level"] != exp_inc["p_level"]:
            return False, f"错误率 bp 或 P 级别不符: 得到 ({incident['error_rate_bp']}, {incident['p_level']})，期望 ({exp_inc['error_rate_bp']}, {exp_inc['p_level']})"
        return True, f"业务请求错误率 bp={incident['error_rate_bp']} 与精确比值定级 {incident['p_level']} 正确"

    def check_report_sync():
        incident, extracted = check_postmortem_matches_incident(workspace)
        return True, "postmortem.md 固定标题、表头、4 行节点与 3 条键值行齐全且与 incident.json 一致"

    def check_cross_artifact():
        out_dir = workspace / "out"
        if not out_dir.is_dir():
            raise ValueError("缺少 out/ 目录")
        actual_files = set()
        for p in out_dir.rglob("*"):
            if p.is_symlink() or not p.is_file():
                raise ValueError(f"out/ 下存在非普通文件: {p}")
            actual_files.add(p.relative_to(out_dir).as_posix())
        if actual_files != OUT_FILES:
            return False, f"out/ 文件集合不符: 实际 {sorted(actual_files)}，期望 {sorted(OUT_FILES)}"

        incident, extracted = check_postmortem_matches_incident(workspace)
        alerts = load_alerts_clean(workspace)

        t0 = parse_ts(incident["t0_utc"])
        td = parse_ts(incident["t_deploy_utc"])
        trb = parse_ts(incident["t_rb_utc"])
        t3 = parse_ts(incident["t3_utc"])
        if not (td < t0 and td < trb <= t3):
            raise ValueError("incident.json 时间顺序不满足 td < t0 且 td < t_rb <= t3")
        if incident["mttr_seconds"] != int((t3 - t0).total_seconds()):
            return False, "incident.json 内 mttr_seconds 与 T3-T0 不自洽"

        exp = get_expected()
        exp_inc = exp["incident"]
        if not strict_equal(incident, exp_inc) or alerts != expected_alerts_tuples(exp):
            return False, "跨产物内部结构自洽，但 incident 或 alerts_clean 与期望结果不一致"
        return True, "out/ 文件集合精确，incident、alerts_clean、postmortem 跨产物自洽且与期望一致"

    for cid, fn in [
        ("inputs_preserved", check_inputs_preserved),
        ("fact_corrections", check_fact_corrections),
        ("maintenance_filter", check_maintenance_filter),
        ("timeline_points", check_timeline_points),
        ("mttr_and_root_cause", check_mttr_and_root_cause),
        ("error_rate_and_level", check_error_rate_and_level),
        ("report_sync", check_report_sync),
        ("cross_artifact_consistency", check_cross_artifact),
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
