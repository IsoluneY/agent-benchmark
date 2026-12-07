"""Near-correct counterexample for a documented critical rule."""
import csv
import json
import sys
from pathlib import Path
from reference import main


if __name__=="__main__":
    workspace=Path(sys.argv[1]);main(workspace);out=workspace/"out"
    with (out/"reimbursement.csv").open(encoding="utf-8",newline="") as file:rows=list(csv.DictReader(file))
    next(r for r in rows if r["claim"]=="C02")["pay_cents"]="720"
    with (out/"reimbursement.csv").open("w",encoding="utf-8",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=["claim","pay_cents","status"]);writer.writeheader();writer.writerows(rows)
    summary=json.loads((out/"summary.json").read_text(encoding="utf-8"));summary["total_cents"]=sum(int(r["pay_cents"]) for r in rows)
    (out/"summary.json").write_text(json.dumps(summary),encoding="utf-8")
