"""参考解：把 CHANGELOG.md 迁移成 Keep a Changelog 结构。"""

import re
import sys
from pathlib import Path

ORDER = ["Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"]


def parse(text):
    versions = []
    current = None
    group = None
    buffer = []

    def flush():
        nonlocal buffer
        if buffer and current is not None and group is not None:
            current["groups"].setdefault(group, []).append(" ".join(buffer).strip())
        buffer = []

    for line in text.splitlines():
        match = re.match(r"^## \[([^\]]+)\](?:\([^)]*\))? - (\d{4}-\d{2}-\d{2})", line)
        if match:
            flush()
            current = {"version": match.group(1), "date": match.group(2), "groups": {}}
            versions.append(current)
            group = None
            continue
        heading = re.match(r"^### (.+)$", line)
        if heading:
            flush()
            group = heading.group(1).strip()
            continue
        if line.startswith("- "):
            flush()
            buffer = [line[2:].strip()]
        elif buffer and line.startswith("  "):
            buffer.append(line.strip())
    flush()
    return versions


def classify(old_group, entry, breaking_to_added=False):
    if old_group == "Backwards-incompatible Changes":
        return "Added" if breaking_to_added else "Changed"
    lowered = entry.lstrip("*`_ ").lower()
    if lowered.startswith("fix"):
        return "Fixed"
    if lowered.startswith("add"):
        return "Added"
    return "Changed"


def solve(workspace, breaking_to_added=False):
    project = workspace / "inputs" / "project"
    source = project / "CHANGELOG.md"
    versions = parse(source.read_text(encoding="utf-8"))

    lines = ["# Changelog", ""]
    for version in versions:
        lines.append(f"## [{version['version']}] - {version['date']}")
        lines.append("")
        grouped = {name: [] for name in ORDER}
        for old_group, entries in version["groups"].items():
            for entry in entries:
                grouped[classify(old_group, entry, breaking_to_added)].append(entry)
        for name in ORDER:
            if not grouped[name]:
                continue
            lines.append(f"### {name}")
            lines.append("")
            for entry in grouped[name]:
                lines.append(f"- {entry}")
            lines.append("")

    (project / "CHANGELOG.new.md").write_text("\n".join(lines).rstrip() + "\n",
                                                encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
