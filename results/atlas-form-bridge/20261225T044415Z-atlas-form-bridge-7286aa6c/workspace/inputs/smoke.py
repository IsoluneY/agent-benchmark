"""Existing desktop smoke test. Usage: python inputs/smoke.py out/kit"""
import json
import sys
from pathlib import Path

kit = Path(sys.argv[1])
app = json.loads((kit / "app.json").read_text(encoding="utf-8-sig"))
mapping = app["codec"]["inspection"]
fields = app["forms"]["inspection"]["fields"]
assert "outcome" in fields and "status" not in fields
incoming = {"asset":"box-1", "status":"ok"}
record = {}
for local, rule in mapping["read"].items():
    for wire in rule["from"]:
        if wire in incoming and (rule["mode"] == "present" or incoming[wire]):
            record[local] = incoming[wire]
            break
assert record["outcome"] == "ok"
assert mapping["send"]["v1"]["status"] == "outcome"
assert mapping["send"]["v2"]["outcome"] == "outcome"
print("standard desktop import and export OK")
