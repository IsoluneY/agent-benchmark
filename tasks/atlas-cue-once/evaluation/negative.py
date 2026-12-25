import sys
from pathlib import Path
from reference import solve

workspace = Path(sys.argv[1])
solve(workspace)
roster = workspace / "inputs/src/desk/roster.mjs"
code = roster.read_text(encoding="utf-8")
assert code.count("output.push(handler(value, cue))") == 1
roster.write_text(code.replace("output.push(handler(value, cue))",
                               "output.push(row.handler(value, cue))"),
                  encoding="utf-8", newline="\n")
