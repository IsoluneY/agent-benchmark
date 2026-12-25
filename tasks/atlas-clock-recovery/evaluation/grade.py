"""Grade the data only, using a curated reconstruction of the corrected frames."""
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


# Independent UTC anchors from the posted station calendar. The clock
# changes at 06:00Z on Nov 1, AFTER that day's first 01:30 opening.
OPENINGS = {
    "2026-10-29": datetime.fromisoformat("2026-10-29T05:30:00Z"),
    "2026-10-30": datetime.fromisoformat("2026-10-30T05:30:00Z"),
    "2026-10-31": datetime.fromisoformat("2026-10-31T05:30:00Z"),
    "2026-11-01": datetime.fromisoformat("2026-11-01T05:30:00Z"),
    "2026-11-02": datetime.fromisoformat("2026-11-02T06:30:00Z"),
}
FIELDS = ("day", "parcel", "lane", "proof", "cents")

# Original evidence rechecked manually. Each row denotes one physical frame
# after clock adjustment, barcode resolution, and migration of live decisions.
# Day is local calendar day; * denotes a clear frame. V identifies a decision.
FRAMES = """
1030 035959 F06 P10 A *
1030 040001 F07 P10 B -
1030 040003 F08 P10 C - V03+
1030 080000 F09 P10 C *
1030 235958 F01 P6006 A - V01+
1030 235958 F20 P901 A *
1031 000000 F02 P6006 B *
1031 000000 F22 P900 C - V18+
1031 000001 F21 P900 A -
1031 000001 F23 P900 B *
1031 000002 F03 P6006 C * V02-
1031 001000 F04 P6006 B *
1031 035957 F18 X2 A -
1031 035959 F14 X2 B -
1031 040000 F24 D7 A - V25+
1031 040003 F16 X2 B - V08+
1031 080000 F10 P10 B *
1031 080000 F19 X2 C * V09-
1101 000000 F05 P6060 A *
1101 035958 F28 D7 C * V22-
1101 035959 F11 P10 A *
1101 040000 F29 D7 B -
1101 040005 F30 D7 A *
1101 042958 F36 G B *
1101 043202 F37 G B *
1101 112959 F25 G A * V19+
1101 112959 F27 G C - V20+
1101 113000 F26 G C *
1101 130000 F12 P10 B * V04-
1101 235959 F31 U B *
1102 000000 F32 U C -
1102 000002 F35 U C -
1102 005957 F34 P10 A -
1102 040000 F13 P10 C *
1031 011400 F41 Q8 C *
1101 012959 F42 AA1 B *
1101 013001 F43 AA1 A *
1101 015957 F38 Q8 B *
1101 015958 F45 R8 A *
1101 015959 F39 Q8 A *
1101 010001 F40 Q8 C -
1101 011500 F46 Z7 A *
1101 012959 F44 AA1 C *
1102 010002 F47 Q8 C *
"""


def truth():
    # Connect all frames of each parcel by transitive proximity.
    rows = []
    for line in FRAMES.strip().splitlines():
        date, clock, key, code, lane, flag, *decision = line.split()
        # The earlier 01:00 hour uses UTC-04. F40, F44 and F46 are in
        # the second hour, even where their displayed times look earlier.
        early = date < "1101" or (date == "1101" and clock < "020000"
                                  and key not in {"F40","F44","F46"})
        zone = timezone(timedelta(hours=-4 if early else -5))
        at = datetime.strptime("2026"+date+clock, "%Y%m%d%H%M%S").replace(tzinfo=zone)
        rows.append((at, key, code, lane, flag, decision[0] if decision else ""))
    clusters = []
    while rows:
        group = [rows.pop()]
        for frame in group:
            nearby = [x for x in rows if x[2] == frame[2]
                      and abs(x[0]-frame[0]) <= timedelta(seconds=2)]
            group.extend(nearby)
            for x in nearby:
                rows.remove(x)
        clusters.append(sorted(group))

    passes, daily, candidates = {}, defaultdict(list), defaultdict(list)
    for group in clusters:
        begin, key, code, entry, _, _ = group[0]
        end, exit_lane = group[-1][0], group[-1][3]
        shifts = max(day for day,opening in OPENINGS.items() if begin>=opening)
        decisions = {f[-1][:-1]: f[1] for f in group if f[-1]}
        flags = {f[-1][-1] for f in group if f[-1]}
        clean = [f[1] for f in group if f[4]=="*"]
        state = {"+":"PASS", "-":"REJECT", "+-":"CONFLICT",
                 "":"AUTO" if clean else "CHECK"}["".join(sorted(flags))]
        passes[key] = dict(parcel=code, start=begin, end=end, entry=entry, exit=exit_lane,
                           day=shifts, frames=sorted(f[1] for f in group),
                           decisions=sorted(decisions), state=state)
        daily[shifts,entry].append((code,state))
        if state in {"AUTO","PASS"}:
            proof = decisions[max(decisions)] if decisions else clean[-1]
            candidates[code,end.date().isoformat()].append((end,exit_lane,proof))

    aggregate = {}
    for key,batch in daily.items():
        counts = Counter(v for _,v in batch)
        distinct = {p for p,v in batch if v in {"PASS","AUTO"}}
        aggregate[key] = (len(batch), counts["PASS"]+counts["AUTO"],
                          counts["CHECK"]+counts["CONFLICT"], counts["REJECT"], len(distinct))

    charged = defaultdict(list)
    ledger = {}
    for (code,day),options in sorted(candidates.items()):
        end,lane,proof = max(options)
        fee = 0
        if all(end-paid > timedelta(days=1) for paid in charged[code]):
            fee = {"A":45,"B":70,"C":95}[lane]
            charged[code].append(end)
        ledger[day,code] = lane,proof,fee

    # Reconstruct the invoice discount independently with exact decimals.
    for day in {day for day,_ in ledger if day>="2026-11-01"}:
        keys = [k for k,v in ledger.items() if k[0] == day and v[-1]]
        shares = {k: Decimal(ledger[k][-1])/10 for k in keys}
        rounded = sum(shares.values()).to_integral_value(rounding=ROUND_HALF_UP)
        extra = int(rounded)-sum(int(v) for v in shares.values())
        for key in keys:
            day,code = key
            lane,proof,price = ledger[key]
            def order(k):
                return (int(shares[k])-shares[k], max(candidates[k[1],k[0]])[0], k[1])
            rank = sum(order(other)<order(key) for other in keys)
            ledger[key] = lane,proof,price-int(shares[key])-int(rank<extra)

    # Find the latest successful receipt per key instead of replaying the queue.
    root = Path(__file__).resolve().parents[1]/"inputs"
    limit = datetime.fromisoformat(json.loads((root/"calibration.json").read_text("utf8"))["cutoff"])
    receipts = {}
    with (root/"previous/receipts.csv").open(encoding="utf8") as f:
        for r in sorted(csv.DictReader(f),key=lambda r:-int(r["seq"])):
            if r["result"]=="OK" and datetime.fromisoformat(r["received"])<=limit:
                receipts.setdefault((r["day"],r["parcel"]),r)
    old = {k:(r["lane"],r["proof"],int(r["cents"])) for k,r in receipts.items() if r["op"]=="PUT"}
    edits = {("DELETE",)+k:v for k,v in old.items() if ledger.get(k)!=v}
    edits.update({("PUT",)+k:v for k,v in ledger.items() if old.get(k)!=v})
    return passes,aggregate,ledger,edits


def no_repeats(pairs):
    d = dict(pairs)
    if len(d)!=len(pairs):
        raise ValueError("duplicate key")
    return d


def table(path,delta=False):
    cols = (("op",) if delta else ())+FIELDS
    result = {}
    try:
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader = csv.DictReader(f,strict=True)
            names = reader.fieldnames or []
            if len(set(names))!=len(names) or not set(cols)<=set(names):
                return {}
            for row in reader:
                if None in row or None in row.values() or not row["cents"].strip().isdecimal():
                    return {}
                key = tuple(row[c] for c in cols[:-3])
                if key in result:
                    return {}
                result[key] = row["lane"],row["proof"],int(row["cents"])
        return result
    except (OSError,ValueError,csv.Error):
        return {}


def stamp(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.tzinfo else None
    except (ValueError,TypeError):
        return None


def objects(items, key):
    out = {}
    if type(items) is not list:
        return out
    for item in items:
        if type(item) is not dict or any(type(item.get(k)) is not str for k in key):
            return {}
        k = tuple(item[f] for f in key)
        if k in out:
            return {}
        out[k] = item
    return out


def grade(work):
    passes,daily,partner,repost = truth()
    folder = work/"out"
    try:
        doc = json.loads((folder/"desk.json").read_text("utf-8-sig"),object_pairs_hook=no_repeats)
    except (OSError,ValueError,RecursionError):
        doc = {}
    if type(doc) is not dict:
        doc = {}
    rows = {k[0]:v for k,v in objects(doc.get("passes"),["id"]).items()}
    summary = objects(doc.get("daily"),["day","lane"])
    ledger = table(folder/"partner.csv")
    changes = table(folder/"repost.csv",True)
    checks = []

    def check(key,got,expected,label):
        wrong = next((k for k,v in expected.items() if got.get(k)!=v),None)
        if wrong is not None:
            label += f" (missing or wrong {wrong})"
        elif set(got)!=set(expected):
            label += " (unexpected rows)"
        checks.append(dict(id=key,passed=got==expected,detail=label))

    def extract(items,fields):
        def norm(field,val):
            if field in {"frames","decisions"}:
                return sorted(val) if type(val) is list and all(type(v) is str for v in val) else None
            if field in {"start","end"} and type(val) is not datetime:
                return stamp(val)
            return val
        return {k:tuple(norm(f,v.get(f)) for f in fields) for k,v in items.items()}

    for key,fields,label in [
        ("groups",("parcel","frames"),"canonical frame sets and parcel assignments"),
        ("timing",("start","end","day"),"corrected intervals and operating days"),
        ("lanes",("entry","exit"),"entry and exit assignments"),
        ("decisions",("decisions","state"),"migrated votes and review states")]:
        check(key,extract(rows,fields),extract(passes,fields),label)
    metrics = extract(summary,("seen","passed","pending","rejected","parcels"))
    values = {k:v if all(type(n) is int for n in v) else None for k,v in metrics.items()}
    check("daily",values,daily,"operational counters and unique approved parcels")
    for key,i in [("carrier",0),("proof",1),("fees",2)]:
        check(key,{k:v[i] for k,v in ledger.items()},{k:v[i] for k,v in partner.items()},
              f"partner {key} by closing day and parcel")
    check("repost",changes,repost,"exact minimal corrections to acknowledged deliveries")
    return checks


if __name__ == "__main__":
    result = grade(Path(sys.argv[1]))
    ok = all(row["passed"] for row in result)
    print(json.dumps(dict(passed=ok,checks=result)))
    sys.exit(0 if ok else 1)
