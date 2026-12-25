"""A plausible mistake: count only pure colors, losing overlapping highlights."""
import json
import sys
from pathlib import Path
from reference import solve


def near_miss(workspace):
    solve(workspace)
    path = workspace / 'out/highlights.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    # Both devices uniquely align this text to the same visible colors.
    only = data['salt']
    assert only['variants'] == 1
    assert any(sum(row) > 1 for row in only['coverage'])
    for row in only['coverage']:
        if sum(row) > 1:
            row[:] = [0, 0, 0]
    path.write_text(json.dumps(data), encoding='utf-8')


if __name__ == '__main__':
    near_miss(Path(sys.argv[1]))
