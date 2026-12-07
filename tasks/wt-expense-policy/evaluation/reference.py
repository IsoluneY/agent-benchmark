import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def solve(workspace):
    read=lambda name:json.loads((workspace/"inputs"/(name+".json")).read_text(encoding="utf-8"))
    claims,rates,approvals,policy=map(read,["claims","rates","approvals","policy"])
    seen=set(); used=defaultdict(int); rows=[]
    for claim in sorted(claims,key=lambda x:x["id"]):
        status="paid"
        if claim["receipt"] in seen: status="duplicate"
        elif claim["id"] not in approvals["approved"]: status="unapproved"
        elif claim["category"] not in policy["daily_cap_cents"]: status="excluded"
        seen.add(claim["receipt"])
        cents=0
        if status=="paid":
            converted=int((Decimal(claim["amount_minor"])*Decimal(rates[claim["currency"]])).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            key=(claim["person"],claim["day"],claim["category"])
            cents=min(converted,max(0,policy["daily_cap_cents"][claim["category"]]-used[key]));used[key]+=cents
        rows.append(dict(claim=claim["id"],pay_cents=cents,status=status))
    return rows


def main(workspace):
    rows=solve(workspace)
    out=workspace/"out";out.mkdir(exist_ok=True)
    with (out/"reimbursement.csv").open("w",encoding="utf-8",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=["claim","pay_cents","status"]);writer.writeheader();writer.writerows(rows)
    summary=dict(total_cents=sum(r["pay_cents"] for r in rows),counts={s:sum(r["status"]==s for r in rows) for s in ["paid","duplicate","unapproved","excluded"]})
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":main(Path(sys.argv[1]))
