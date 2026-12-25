from pathlib import Path
import sys


def solve(root, omit_player=False):
    src = root / "inputs/src"

    def patch(path, changes):
        target = src / path
        text = target.read_text(encoding="utf-8")
        for old, new in changes:
            assert text.count(old) == 1
            text = text.replace(old, new)
        target.write_text(text, encoding="utf-8", newline="\n")

    patch("tools/ribbon.mjs", [
        ("return [width, stops]", "return {width, stops}"),
        ("const [width]", "const {width}"),
    ])
    patch("studio/preview.mjs", [
        ("const [width, stops]", "const {width, stops}"),
        ("const [, stops]", "const {stops}"),
    ])
    patch("line/dispatch.mjs", [
        ("const [advance, ticks] = route('measure', item)", """const size = route('measure', item)
    const [advance, ticks] = item.kind === 'ribbon' ? [size.width, size.stops] : size"""),
    ])
    if not omit_player:
        patch("pocket/board.mjs", [
            ("return panel.get(name)(...input)", """const result = panel.get(name)(...input)
  return name === 'MEASURERIBBON' ? [result.width, result.stops] : result"""),
        ])


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
