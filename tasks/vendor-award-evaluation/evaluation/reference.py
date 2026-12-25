import csv
import json
import sys
from decimal import Decimal, ROUND_HALF_UP, getcontext
from functools import lru_cache
from pathlib import Path

getcontext().prec = 50
BID_DATE = "2026-11-20"
PERF_MIN_CP = 6000
DIFF_LIMIT_CP = 800
CAPACITY = 2
CORRECTIONS = [("N-01", "600"), ("N-02", "800"), ("N-03", "3500")]


def round_int(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_scores(inputs):
    with (inputs / "suppliers.csv").open(encoding="utf-8-sig", newline="") as f:
        suppliers = {r["supplier_id"]: r for r in csv.DictReader(f)}
    with (inputs / "limits.csv").open(encoding="utf-8-sig", newline="") as f:
        limits = {r["track"]: int(r["max_price_excl_tax_cents"]) for r in csv.DictReader(f)}
    with (inputs / "bids.csv").open(encoding="utf-8-sig", newline="") as f:
        bids = list(csv.DictReader(f))
    rows = []
    by_track = {track: [] for track in sorted(limits)}
    for b in bids:
        sup = suppliers[b["supplier_id"]]
        tax_bp = int(b["tax_pct"]) * 100
        excl = round_int(Decimal(int(b["price_incl_tax_cents"])) * Decimal(10000) / Decimal(10000 + tax_bp))
        reason = ""
        if sup["blacklisted"] == "true":
            reason = "blacklisted"
        elif sup["cert_expiry_date"] < BID_DATE:
            reason = "cert_expired"
        elif excl > limits[b["track"]]:
            reason = "over_limit"
        elif int(sup["perf_cp"]) < PERF_MIN_CP:
            reason = "low_perf"
        row = {
            "track": b["track"], "supplier_id": b["supplier_id"],
            "price_excl_tax_cents": excl, "qualified": "false" if reason else "true",
            "disqualify_reason": reason, "total_score_cp": 0,
        }
        rows.append(row)
        by_track[b["track"]].append(row)
    for track, track_rows in by_track.items():
        qualified = [r for r in track_rows if r["qualified"] == "true"]
        if not qualified:
            continue
        minimum = min(r["price_excl_tax_cents"] for r in qualified)
        for r in qualified:
            sup = suppliers[r["supplier_id"]]
            price = Decimal(minimum) * Decimal(5000) / Decimal(r["price_excl_tax_cents"])
            other = (Decimal(int(sup["perf_cp"])) * 35 + Decimal(int(sup["tech_cp"])) * 15) / Decimal(100)
            r["total_score_cp"] = round_int(price + other)
    return sorted(rows, key=lambda r: (r["track"], r["supplier_id"])), suppliers, sorted(limits)


def ranked_tracks(score_rows, suppliers, tracks):
    result = {}
    for track in tracks:
        qual = [r for r in score_rows if r["track"] == track and r["qualified"] == "true"]
        result[track] = sorted(qual, key=lambda r: (-r["total_score_cp"], r["supplier_id"]))
    return result


def options_for(ranked):
    """Each option is (value, ((supplier_id, share_pct, rank), ...))."""
    options = []
    for r in ranked:
        options.append((r["total_score_cp"] * 100, ((r["supplier_id"], 100, 1),)))
    for i, c1 in enumerate(ranked):
        for c2 in ranked[i + 1:]:
            if c2["related_group_id"] == c1["related_group_id"]:
                continue
            diff = c1["total_score_cp"] - c2["total_score_cp"]
            if diff < DIFF_LIMIT_CP:
                value = c1["total_score_cp"] * 70 + c2["total_score_cp"] * 30
                options.append((value, ((c1["supplier_id"], 70, 1), (c2["supplier_id"], 30, 2))))
    return options


def attach_groups(ranked, suppliers):
    for rows in ranked.values():
        for r in rows:
            r["related_group_id"] = suppliers[r["supplier_id"]]["related_group_id"]


def optimize_awards(ranked, supplier_ids, tracks):
    supplier_ids = sorted(supplier_ids)
    index = {sid: i for i, sid in enumerate(supplier_ids)}
    track_options = {t: options_for(ranked[t]) for t in tracks}

    @lru_cache(maxsize=None)
    def dp(pos, usage):
        if pos == len(tracks):
            return 0, ()
        track = tracks[pos]
        best = None
        feasible = []
        for value, rows in track_options[track]:
            if all(usage[index[sid]] < CAPACITY for sid, _, _ in rows):
                feasible.append((value, rows))
        if not ranked[track] and not feasible:
            rest_value, rest_plan = dp(pos + 1, usage)
            return rest_value, ((track, 0, ()),) + rest_plan
        if not feasible:
            rest_value, rest_plan = dp(pos + 1, usage)
            best = (rest_value, ((track, 0, ()),) + rest_plan)
        for value, rows in feasible:
            new_usage = list(usage)
            for sid, _, _ in rows:
                new_usage[index[sid]] += 1
            rest_value, rest_plan = dp(pos + 1, tuple(new_usage))
            candidate = (value + rest_value, ((track, value, rows),) + rest_plan)
            if best is None or candidate[0] > best[0]:
                best = candidate
        return best

    return dp(0, (0,) * len(supplier_ids))


def local_greedy(ranked, supplier_ids, tracks):
    usage = {sid: 0 for sid in supplier_ids}
    plan = []
    for track in tracks:
        feasible = []
        for value, rows in options_for(ranked[track]):
            if all(usage[sid] < CAPACITY for sid, _, _ in rows):
                feasible.append((value, rows))
        if not feasible:
            plan.append((track, 0, ()))
            continue
        value, rows = max(feasible, key=lambda x: x[0])
        for sid, _, _ in rows:
            usage[sid] += 1
        plan.append((track, value, rows))
    return sum(x[1] for x in plan), tuple(plan)


def independent_uncapped_value(ranked, tracks):
    return sum(max((x[0] for x in options_for(ranked[t])), default=0) for t in tracks)


def write_outputs(out, score_rows, plan, tracks):
    with (out / "scores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["track", "supplier_id", "price_excl_tax_cents", "qualified", "disqualify_reason", "total_score_cp"])
        for r in score_rows:
            w.writerow([r["track"], r["supplier_id"], r["price_excl_tax_cents"], r["qualified"], r["disqualify_reason"], r["total_score_cp"]])
    awards = []
    per_track = {}
    for track, value, rows in plan:
        per_track[track] = value
        for sid, share, rank in rows:
            awards.append({"track": track, "supplier_id": sid, "share_pct": share, "rank": rank})
    awards.sort(key=lambda r: (r["track"], r["rank"], r["supplier_id"]))
    with (out / "award.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["track", "supplier_id", "share_pct", "rank"])
        for r in awards:
            w.writerow([r["track"], r["supplier_id"], r["share_pct"], r["rank"]])
    awarded = {t for t, value, rows in plan if rows}
    summary = {
        "track_count": len(tracks),
        "awarded_track_count": len(awarded),
        "failed_tracks": sorted(set(tracks) - awarded),
        "total_awardee_rows": len(awards),
        "objective_value_cp": sum(per_track.values()),
        "per_track_value_cp": {t: per_track.get(t, 0) for t in tracks},
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out / "corrections.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ref_id", "corrected_value"])
        w.writerows(CORRECTIONS)


def solve(workspace, mode="optimal"):
    workspace = Path(workspace)
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    score_rows, suppliers, tracks = compute_scores(workspace / "inputs")
    ranked = ranked_tracks(score_rows, suppliers, tracks)
    attach_groups(ranked, suppliers)
    if mode == "local_greedy":
        _, plan = local_greedy(ranked, suppliers.keys(), tracks)
    else:
        _, plan = optimize_awards(ranked, suppliers.keys(), tracks)
    write_outputs(out, score_rows, plan, tracks)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
