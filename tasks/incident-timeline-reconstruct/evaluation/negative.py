import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # Near-miss: apply obsolete B rule dropping ALL maintenance-window alerts (including critical).
    # solve regenerates incident.json and postmortem.md from the same shifted timeline so report_sync
    # remains internally consistent, while maintenance_filter reliably fails.
    solve(Path(sys.argv[1]), drop_all_maintenance_alerts=True)
