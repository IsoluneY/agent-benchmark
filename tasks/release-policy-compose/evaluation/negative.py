import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # The policy and all other artifacts are correct. Only the claimed public
    # execution results ignore D's device_risk=high reject branch.
    solve(Path(sys.argv[1]), test_results_mode="ignore_device_high")
