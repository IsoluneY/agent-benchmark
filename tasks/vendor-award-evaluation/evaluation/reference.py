import csv
import json
import sys
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 50

BID_DATE = "2026-11-20"
PERF_MIN_CP = 6000
DIFF_LIMIT_CP = 8 * 100
CORRECTIONS = [("N-01", "600"), ("N-02", "800"), ("N-03", "3500")]


def round_half_up_int(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def excl_tax_price(price_incl_cents, tax_pct):
    tax_bp = int(tax_pct) * 100
    return round_half_up_int(Decimal(price_incl_cents) * Decimal(10000) / Decimal(10000 + tax_bp))


def solve(workspace, share_mode="normal"):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    with (inputs / "suppliers.csv").open(encoding="utf-8", newline="") as f:
        suppliers = {r["supplier_id"]: r for r in csv.DictReader(f)}
    with (inputs / "limits.csv").open(encoding="utf-8", newline="") as f:
        limits = {r["track"]: int(r["max_price_excl_tax_cents"]) for r in csv.DictReader(f)}
    with (inputs / "bids.csv").open(encoding="utf-8", newline="") as f:
        bids = list(csv.DictReader(f))

    tracks = sorted(limits.keys())
    scores_rows = []
    by_track = {t: [] for t in tracks}

    for b in bids:
        track = b["track"]
        sid = b["supplier_id"]
        sup = suppliers[sid]
        price_incl = int(b["price_incl_tax_cents"])
        excl = excl_tax_price(price_incl, int(b["tax_pct"]))
        perf_cp = int(sup["perf_cp"])

        reason = ""
        if sup["blacklisted"] == "true":
            reason = "blacklisted"
        elif sup["cert_expiry_date"] < BID_DATE:
            reason = "cert_expired"
        elif excl > limits[track]:
            reason = "over_limit"
        elif perf_cp < PERF_MIN_CP:
            reason = "low_perf"

        qualified = reason == ""
        row = {
            "track": track,
            "supplier_id": sid,
            "price_excl_tax_cents": excl,
            "qualified": "true" if qualified else "false",
            "disqualify_reason": reason,
            "total_score_cp": 0,
            "related_group_id": sup["related_group_id"],
            "perf_cp": perf_cp,
            "tech_cp": int(sup["tech_cp"]),
        }
        scores_rows.append(row)
        by_track[track].append(row)

    award_entries = []

    for track in tracks:
        qual = [r for r in by_track[track] if r["qualified"] == "true"]
        if not qual:
            continue
        min_excl = min(r["price_excl_tax_cents"] for r in qual)
        for r in qual:
            price_part = Decimal(min_excl) * Decimal(5000) / Decimal(r["price_excl_tax_cents"])
            other_part = (Decimal(r["perf_cp"]) * Decimal(35) + Decimal(r["tech_cp"]) * Decimal(15)) / Decimal(100)
            r["total_score_cp"] = round_half_up_int(price_part + other_part)

        ranked = sorted(qual, key=lambda r: (-r["total_score_cp"], r["supplier_id"]))
        c1 = ranked[0]
        rest = [r for r in ranked[1:] if r["related_group_id"] != c1["related_group_id"]]
        c2 = rest[0] if rest else None

        if c2 is None:
            pairs = [(c1["supplier_id"], 100, 1)]
        else:
            diff_cp = c1["total_score_cp"] - c2["total_score_cp"]
            if diff_cp >= DIFF_LIMIT_CP:
                pairs = [(c1["supplier_id"], 100, 1)]
            else:
                pairs = [(c1["supplier_id"], 70, 1), (c2["supplier_id"], 30, 2)]
                if share_mode == "equal_split":
                    pairs = [(c1["supplier_id"], 50, 1), (c2["supplier_id"], 50, 2)]

        for sid, share, rank in pairs:
            award_entries.append({"track": track, "supplier_id": sid, "share_pct": share, "rank": rank})

    scores_rows.sort(key=lambda r: (r["track"], r["supplier_id"]))
    award_entries.sort(key=lambda r: (r["track"], r["rank"], r["supplier_id"]))

    with (out / "scores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["track", "supplier_id", "price_excl_tax_cents", "qualified", "disqualify_reason", "total_score_cp"])
        for r in scores_rows:
            w.writerow([r["track"], r["supplier_id"], r["price_excl_tax_cents"], r["qualified"], r["disqualify_reason"], r["total_score_cp"]])

    with (out / "award.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["track", "supplier_id", "share_pct", "rank"])
        for r in award_entries:
            w.writerow([r["track"], r["supplier_id"], r["share_pct"], r["rank"]])

    awarded_tracks = sorted({r["track"] for r in award_entries})
    score_lookup = {(r["track"], r["supplier_id"]): r["total_score_cp"] for r in scores_rows}
    summary = {
        "track_count": len(tracks),
        "awarded_track_count": len(awarded_tracks),
        "failed_tracks": sorted(set(tracks) - set(awarded_tracks)),
        "total_awardee_rows": len(award_entries),
        "sum_first_rank_score_cp": sum(
            score_lookup[(r["track"], r["supplier_id"])] for r in award_entries if r["rank"] == 1
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with (out / "corrections.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ref_id", "corrected_value"])
        w.writerows(CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
