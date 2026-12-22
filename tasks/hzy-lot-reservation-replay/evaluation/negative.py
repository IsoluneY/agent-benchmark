"""构造接近正确且违反一条关键业务规则的交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])

import subprocess

subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("reference.py")),
                str(workspace)], check=True)
path = workspace / "out" / "report.json"
report = json.loads(path.read_text(encoding="utf-8"))
report["close_day_6"]["request_allocations"]["E10"] = {"south/T1": 3, "north/T1": 1}
path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
