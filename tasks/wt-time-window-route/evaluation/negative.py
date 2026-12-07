"""Keep the correct route and distance but put the first service before arrival/open."""
import json
from pathlib import Path
import sys
from reference import main


def negative(workspace):
    main(workspace)
    file = workspace / 'out/route.json'
    plan = json.loads(file.read_text(encoding='utf-8'))
    plan['service_starts'][0] = 2
    file.write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    negative(Path(sys.argv[1]))
