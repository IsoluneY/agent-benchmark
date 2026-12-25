"""A depot override silently loses the distinction between absent and cleared."""
import sys
from pathlib import Path

from reference import build, read, save

file = build(Path(sys.argv[1])) / "profiles/local.json"
patch = read(file)
patch[0]["value"]["outcome"]["mode"] = "nonempty"
save(file, patch)
