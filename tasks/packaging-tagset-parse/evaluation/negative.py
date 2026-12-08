import sys
from pathlib import Path

from reference import solve


# 只改了 tags.py：新接口正确、自测脚本也能跑通，
# 但 utils.parse_wheel_filename 仍把 TagSet 当成 tag 集合塞进返回值。
solve(Path(sys.argv[1]), defective=True)
