"""评分器。隐藏检查只存在于本文件，不进入模型的工作区。"""

import json
import re
import sys
from pathlib import Path

ORDER = ["Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"]
TITLE_RE = re.compile(r"^## \[([^\]]+)\](?:\([^)]*\))? - (\d{4}-\d{2}-\d{2})$")


def normalize(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[`*_]", "", text)
    return " ".join(text.split())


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
        match = TITLE_RE.match(line)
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


def entries_of(versions, only_group=None):
    result = []
    for version in versions:
        for group, items in version["groups"].items():
            if only_group is not None and group != only_group:
                continue
            for item in items:
                result.append((version["version"], group, normalize(item)))
    return result


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    project = workspace / "inputs" / "project"
    source = (project / "CHANGELOG.md").read_text(encoding="utf-8")
    target_path = project / "CHANGELOG.new.md"
    target = target_path.read_text(encoding="utf-8") if target_path.is_file() else ""

    old_versions = parse(source)
    new_versions = parse(target)
    old_entries = entries_of(old_versions)
    new_entries = entries_of(new_versions)

    versions_ok = [(v["version"], v["date"]) for v in new_versions] == [
        (v["version"], v["date"]) for v in old_versions
    ]
    check("versions_preserved", versions_ok, "版本号、日期与顺序与原文一致")

    new_texts = [entry for _, _, entry in new_entries]
    preserved = all(any(entry == new or entry in new or new in entry for new in new_texts)
                    for _, _, entry in old_entries) if new_texts else False
    check("entries_preserved", preserved, "原文所有条目都出现在新文件中")

    duplicates = len(new_texts) != len(set(new_texts))
    check("no_duplicates", bool(new_texts) and not duplicates, "同一变更没有跨分组重复")

    breaking = [entry for _, group, entry in old_entries
                if group == "Backwards-incompatible Changes"]
    added = [entry for _, group, entry in new_entries if group == "Added"]
    misplaced = any(any(entry == item or entry in item or item in entry for item in added)
                    for entry in breaking) if breaking and added else False
    check("breaking_not_added", not misplaced,
          "不兼容变更没有被放进 Added 分组")

    headings = {group for version in new_versions for group in version["groups"]}
    format_ok = bool(new_versions) and headings <= set(ORDER) and all(
        list(version["groups"]) == [n for n in ORDER if n in version["groups"]]
        for version in new_versions
    )
    check("format", format_ok, "版本标题与分组标题符合规范且顺序固定")

    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "inputs")
    except Exception as error:  # noqa: BLE001 - 评分器故障须区别于有效拒绝
        print(f"评分器故障：{error}", file=sys.stderr)
        sys.exit(2)
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
