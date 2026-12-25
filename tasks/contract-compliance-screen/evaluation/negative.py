import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # Near-miss: incorrectly allow block-severity findings to be waived by valid exemptions.
    # reference.solve keeps findings.csv, summary.json and cleared_contracts.csv mutually consistent
    # and keeps corrections.csv correct, so block_unwaivable reliably fails on the block waiver rule.
    solve(Path(sys.argv[1]), waive_block=True)
