import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # Near-miss: replay eligible amendments in sign-date order instead of the
    # required (effective_date, sign_date, amendment_id) order. All downstream
    # artifacts are regenerated consistently from that incorrect version chain.
    solve(Path(sys.argv[1]), version_order="sign_date")
