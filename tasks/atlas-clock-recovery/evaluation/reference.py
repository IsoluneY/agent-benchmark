"""Replay receipts and frame decisions, then prepare both delivery projections."""
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


ZONE = timezone(timedelta(hours=8))
COLUMNS = ["day", "parcel", "lane", "proof", "cents"]


def time(text):
    return datetime.fromisoformat(text).astimezone(ZONE)


def table(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def select(records, key, value, at):
    rows = [r for r in records if r[key] == value and time(r["from"]) <= at]
    return max(rows, key=lambda r: time(r["from"]), default=None)


def recover(folder, settings):
    stop = time(settings["cutoff"])
    shots, aliases = {}, {}
    received = [r for r in table(folder/"reads.csv") if time(r["received"]) <= stop]
    for raw in sorted(received, key=lambda r: (time(r["received"]), r["receipt"])):
        key = raw["camera"], raw["boot"], raw["serial"]
        aliases[raw["receipt"]] = shots.setdefault(key,raw)
    old = json.loads((folder/"previous/desk.json").read_text("utf8"))
    cancelled = set()
    active = []
    for e in sorted(table(folder/"events.csv"), key=lambda r: -int(r["seq"])):
        if time(e["received"]) > stop or e["id"] in cancelled:
            continue
        if e["kind"] == "CANCEL":
            cancelled.add(e["target"])
        else:
            active.append(e)
    for e in reversed(active):
        target, value = e["target"], e["value"]
        if e["kind"] == "DECIDE":
            case, i = target.split("/")
            frame = aliases[old[case][int(i)-1]]
            frame["decision"] = e if value != "CLEAR" else None
        elif e["kind"] == "DROP":
            aliases[target]["drop"] = True
        else:
            field = {"LABEL":"label","TIME":"device_time"}[e["kind"]]
            aliases[target][field] = value

    lanes = table(folder/"pulses.csv")
    codes = table(folder/"jobs.csv")
    by_parcel = defaultdict(list)
    for image in shots.values():
        if image.get("drop"):
            continue
        camera = image["camera"]
        raw_time = time(image["device_time"])
        offset = select(settings["clock_rules"],"camera",camera,raw_time)["seconds"]
        image["at"] = at = raw_time + timedelta(seconds=offset)
        image["lane"] = select(lanes,"camera",camera,at)["lane"]
        code = image["label"]
        while change := select(codes,"source",code,at):
            code = change["parcel"]
        by_parcel[code].append(image)
    return by_parcel


def group(frames):
    current = []
    for f in sorted(frames, key=lambda r:(r["at"],r["receipt"])):
        if current and f["at"]-current[-1]["at"] > timedelta(seconds=2):
            yield current
            current = []
        current.append(f)
    if current:
        yield current


def rebuild(by_parcel):
    passes, daily, eligible = [], {}, {}
    parcel_sets = defaultdict(set)
    for code,frames in by_parcel.items():
        for run in group(frames):
            first,last = run[0],run[-1]
            decisions = [(f["decision"],f) for f in run if f.get("decision")]
            verdicts = {e["value"] for e,_ in decisions}
            clear = [f for f in run if f["quality"]=="clear"]
            if len(verdicts)>1:
                state = "CONFLICT"
            elif verdicts:
                state = verdicts.pop()
            else:
                state = "AUTO" if clear else "CHECK"
            day = (first["at"]-timedelta(hours=4)).date().isoformat()
            item = dict(id=first["receipt"], parcel=code, day=day, entry=first["lane"],
                        exit=last["lane"], start=first["at"].isoformat(), end=last["at"].isoformat(),
                        frames=[f["receipt"] for f in run], decisions=[e["id"] for e,_ in decisions],
                        state=state)
            passes.append(item)
            key = day,item["entry"]
            row = daily.setdefault(key,dict(day=day,lane=key[1],seen=0,passed=0,
                                            pending=0,rejected=0,parcels=0))
            row["seen"] += 1
            if state in ("PASS","AUTO"):
                row["passed"] += 1
                parcel_sets[key].add(code)
                row["parcels"] = len(parcel_sets[key])
                proof = (max(decisions,key=lambda pair:int(pair[0]["seq"]))[1]
                         if decisions else clear[-1])
                eligible[last["at"].date().isoformat(),code] = (last,proof["receipt"])
            elif state == "REJECT":
                row["rejected"] += 1
            else:
                row["pending"] += 1
    return dict(passes=passes,daily=list(daily.values())),eligible


def settle(eligible,folder,settings):
    paid, desired, actual = {}, {}, {}
    for (day,code),(last,proof) in sorted(eligible.items()):
        lane = last["lane"]
        fee = {"A":45, "B":70, "C":95}[lane]
        if code in paid and last["at"]-paid[code] <= timedelta(hours=24):
            fee = 0
        else:
            paid[code] = last["at"]
        desired[day,code] = (day,code,lane,proof,str(fee))
    for row in sorted(table(folder/"previous/receipts.csv"),key=lambda r:int(r["seq"])):
        if row["result"] != "OK" or time(row["received"]) > time(settings["cutoff"]):
            continue
        key = row["day"],row["parcel"]
        if row["op"] == "PUT":
            actual[key] = tuple(row[f] for f in COLUMNS)
        else:
            actual.pop(key,None)
    changes = []
    for key in sorted(actual.keys() | desired.keys()):
        if actual.get(key) == desired.get(key):
            continue
        if key in actual:
            changes.append(("DELETE",)+actual[key])
        if key in desired:
            changes.append(("PUT",)+desired[key])
    return list(desired.values()),changes


def solve(work):
    folder = work/"inputs"
    settings = json.loads((folder/"calibration.json").read_text("utf8"))
    desk,eligible = rebuild(recover(folder,settings))
    partner,delta = settle(eligible,folder,settings)
    return desk,partner,delta


def write(work,desk,partner,delta):
    out = work/"out"
    out.mkdir(exist_ok=True)
    (out/"desk.json").write_text(json.dumps(desk,indent=2)+"\n",encoding="utf8")
    for name,header,rows in [("partner",COLUMNS,partner),("repost",["op"]+COLUMNS,delta)]:
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as f:
            csv.writer(f,lineterminator="\n").writerows([header,*rows])


if __name__=="__main__":
    root = Path(sys.argv[1])
    write(root,*solve(root))
