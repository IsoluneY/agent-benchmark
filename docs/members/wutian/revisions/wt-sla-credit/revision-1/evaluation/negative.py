"""Near-correct counterexample for a documented critical rule."""
import csv
import json
import sys
from pathlib import Path
from reference import main


if __name__=="__main__":
    workspace=Path(sys.argv[1]);main(workspace);out=workspace/"out"
    file=out/"sla-audit.json";value=json.loads(file.read_text(encoding="utf-8"));value["downtime_minutes"]+=10;value["credit_cents"]+=200
    file.write_text(json.dumps(value),encoding="utf-8")
