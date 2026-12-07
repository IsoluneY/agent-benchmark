"""Near-correct counterexample for a documented critical rule."""
import csv
import json
import sys
from pathlib import Path
from reference import main


if __name__=="__main__":
    workspace=Path(sys.argv[1]);main(workspace);out=workspace/"out"
    file=out/"upgrade-plan.json";value=json.loads(file.read_text(encoding="utf-8"));next(r for r in value["upgrades"] if r["package"]=="net")["to"]="1.3.0"
    file.write_text(json.dumps(value),encoding="utf-8")
