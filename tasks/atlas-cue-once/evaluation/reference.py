"""Apply one delivery gate to both live sends and recorded shortcuts."""
from pathlib import Path
import sys


def solve(workspace, early_filter=False):
    src = workspace / "inputs/src"
    roster = src / "desk/roster.mjs"
    live = src / "desk/live.mjs"
    pads = src / "console/pads.mjs"
    rehearsal = src / "console/rehearsal.mjs"

    def edit(path, *pairs):
        source = path.read_text(encoding="utf-8")
        for a, b in pairs:
            assert source.count(a) == 1, (path, a)
            source = source.replace(a, b)
        path.write_text(source, encoding="utf-8", newline="\n")

    gate = """
export function deliver(desk, rows, cue, value) {
  const output = []
  for (const row of rows) {
    if (row.spent) continue
    if (row.once) {
      row.spent = true
      book(desk).delete(row)
    }
    const { handler } = row
    output.push(handler(value, cue))
  }
  return output
}
"""
    if early_filter:
        gate = gate.replace("of rows) {\n    if (row.spent) continue",
                            "of rows.filter(r => !r.spent)) {")
    roster.write_text(roster.read_text(encoding="utf-8") + gate, encoding="utf-8", newline="\n")
    edit(live, ("book, lineup", "book, lineup, deliver"),
         ("{ rank = 0 }", "{ rank = 0, once = false }"),
         ("const row = { cue, handler, rank }", "const row = { cue, handler, rank, once, spent: false }"),
         ("row => ({ ...row })", "({ cue, handler, rank }) => ({ cue, handler, rank })"),
         ("lineup(this, cue).map(({ handler }) => handler(value, cue))",
          "deliver(this, lineup(this, cue), cue, value)"))
    edit(pads, ("{ lineup }", "{ lineup, deliver }"), (".map(row => row.handler)", ""),
         ("actions.map(run => run(value, cue))", "deliver(desk, actions, cue, value)"))
    edit(rehearsal, ("import { CueDesk }", "import { book } from '../desk/roster.mjs'\nimport { CueDesk }"),
         ("desk.entries()", "book(desk)"))


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
