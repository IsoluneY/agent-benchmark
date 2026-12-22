"""Apply one realistic contract regression to the reference SQL."""

import json
from pathlib import Path
import sys

evaluation = Path(__file__).resolve().parent
manifest = json.loads((evaluation / "manifest.json").read_text(encoding="utf-8"))
source = (evaluation / "reference.sql").read_text(encoding="utf-8")
assert source.count(manifest["negative_from"]) == 1
output = Path(sys.argv[1]) / "out"
output.mkdir(exist_ok=True)
(output / "query.sql").write_text(source.replace(manifest["negative_from"],
                                               manifest["negative_to"]), encoding="utf-8")
