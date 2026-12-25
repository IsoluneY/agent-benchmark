"""Upgrade the on-device export. Rebuild search from a copy of the pending state."""
import csv
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rename(data):
    if "status" in data:
        data.setdefault("outcome", data.pop("status"))


def adapter(data):
    rename(data)
    rule = data["outcome"]
    rule["from"].insert(0, "outcome")
    rule["mode"] = "present"


def path(name):
    return "outcome" if name == "status" else name


def map_values(mapping):
    return {k: path(v) for k, v in mapping.items()}


def upgrade_app(kit):
    app = read(kit / "app.json")
    app["revision"] = 8
    form = app["forms"]["inspection"]
    rename(form["fields"])
    rename(form["initial"])
    form["sort"] = list(map(path, form["sort"]))
    for rule in form["constraints"]:
        for k in ("if", "require"):
            rule[k] = path(rule[k])
    codec = app["codec"]["inspection"]
    adapter(codec["read"])
    rename(codec["send"]["v2"])
    for version, mapping in codec["send"].items():
        codec["send"][version] = map_values(mapping)
    app["index"]["inspection/by-status"]["projection"]["status"] = "outcome"
    save(kit / "app.json", app)

    depot = [
        ("/forms/inspection/fields/outcome/label", "yard_status"),
        ("/forms/inspection/initial/outcome", "hold"),
        ("/forms/inspection/sort", ["asset", "outcome"]),
        ("/codec/inspection/read/outcome/from", ["outcome", "status", "result"]),
        ("/codec/inspection/send/v1", {**codec["send"]["v1"], "legacy_result": "outcome"}),
        ("/index/handover~1by-status/projection/status", "inspection.status")
    ]
    save(kit / "profiles/depot.json", [{"op": "replace", "path": p, "value": v} for p, v in depot])
    offline = read(kit / "profiles/local.json")
    adapter(offline[0]["value"])
    offline[1]["value"]["if"] = "outcome"
    rename(offline[2]["value"])
    offline[2]["value"] = map_values(offline[2]["value"])
    save(kit / "profiles/local.json", offline)


def upgrade_views(kit):
    widgets = read(kit / "widgets.json")

    def walk(node, depth):
        if node.tag == "use" and "bind" not in node.attrib:
            field = widgets[node.get("widget")]["defaultField"]
            if field == "status" and not depth:
                node.set("bind", "outcome")
        for key in ("bind", "when"):
            if key in node.attrib:
                value = node.get(key)
                if value in ("/status", "../" * depth + "status"):
                    node.set(key, value[:-6] + "outcome")
        for child in node:
            walk(child, depth + int(node.tag == "repeat"))

    for source in (kit / "views").glob("*.xml"):
        page = ET.parse(source)
        for screen in page.findall("screen"):
            if screen.get("form") == "inspection":
                walk(screen, 0)
        page.write(source, encoding="utf-8")

    source = kit / "reports.csv"
    with source.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    for row in rows:
        if row[0] == "inspection":
            row[1] = path(row[1])
    with source.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)


def upgrade_store(kit):
    data = kit / "data"
    drafts, queue = read(data / "drafts.json"), read(data / "queue.json")
    for row in drafts:
        if row["form"] == "inspection":
            rename(row["body"])
    save(data / "drafts.json", drafts)
    stage = {row["id"]: deepcopy(row) for row in drafts}
    for event in queue:
        if event["kind"] != "edit":
            continue
        record = stage[event["record"]]
        write, remove = event["set"], event["remove"]
        if record["form"] == "inspection":
            if "outcome" in write or "outcome" in remove:
                write.pop("status", None)
                event["remove"] = [key for key in remove if key != "status"]
            else:
                rename(write)
                event["remove"] = list(map(path, remove))
        record["body"].update(write)
        for key in event["remove"]:
            record["body"].pop(key, None)
    save(data / "queue.json", queue)

    search = {}
    for query, rule in read(kit / "app.json")["index"].items():
        search[query] = {}
        for key, row in stage.items():
            if row["form"] != rule["source"]:
                continue
            values = {}
            for heading, ref in rule["projection"].items():
                obj = row["body"]
                for part in ref.split("."):
                    if part not in obj:
                        break
                    obj = obj[part]
                else:
                    values[heading] = obj
            search[query][key] = values
    save(data / "search.json", search)


def build(workspace):
    kit = workspace / "out/kit"
    shutil.copytree(workspace / "inputs/export", kit)
    upgrade_app(kit)
    upgrade_views(kit)
    upgrade_store(kit)
    return kit


if __name__ == "__main__":
    build(Path(sys.argv[1]))
