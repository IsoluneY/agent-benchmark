import json
import sys
from pathlib import Path


def solve(workspace):
    read=lambda name:json.loads((workspace/"inputs"/(name+".json")).read_text(encoding="utf-8"))
    outages,maintenance,policy=map(read,["outages","maintenance","policy"])
    exempt={m for record in maintenance if record["approved"] for m in range(record["start"],record["end"])}
    minutes=set();included=[]
    for record in outages:
        if record["service"]!=policy["service"] or record["severity"] not in policy["count_severities"]:continue
        remaining=set(range(max(record["start"],policy["start"]),min(record["end"],policy["end"]))) - exempt
        if remaining:included.append(record["id"]);minutes|=remaining
    total=len(minutes)
    return dict(downtime_minutes=total,credit_cents=max(0,total-policy["free_minutes"])*policy["credit_per_minute_cents"],counted_incidents=sorted(included))


def main(workspace):
    out=workspace/"out";out.mkdir(exist_ok=True)
    (out/"sla-audit.json").write_text(json.dumps(solve(workspace),indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":main(Path(sys.argv[1]))
