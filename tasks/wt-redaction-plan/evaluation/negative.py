"""Near-correct counterexample for a documented critical rule."""
import csv
import json
import sys
from pathlib import Path
from reference import main


if __name__=="__main__":
    workspace=Path(sys.argv[1]);main(workspace);out=workspace/"out"
    file=out/"redaction-plan.json";value=json.loads(file.read_text(encoding="utf-8"));value["documents"][0]["redact_fields"].remove("f3");value["documents"][1]["redact_fields"].remove("g3")
    file.write_text(json.dumps(value),encoding="utf-8")
