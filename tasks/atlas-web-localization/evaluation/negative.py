"""An unexercised alternative route only exhausts credit after repeated handovers."""
import json
import sys
from pathlib import Path

from reference import solve


def near_miss(workspace):
    solve(workspace)
    path = workspace / "out/relay.json"
    relay = json.loads(path.read_text(encoding="utf-8"))
    route = relay["states"]["16"]["to"]
    assert route["scan"] == "21"
    route["scan"] = "5"
    path.write_text(json.dumps(relay), encoding="utf-8")


if __name__ == "__main__":
    near_miss(Path(sys.argv[1]))
