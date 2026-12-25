"""Interpret only declarative bundle data and test the three mounted profiles."""
import csv
import json
import sys
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path

ORIGINAL = Path(__file__).resolve().parents[1] / "inputs/export"


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate key")
    return data


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def same(left, right):
    def as_text(obj):
        return json.dumps(obj, sort_keys=True, allow_nan=False)
    return as_text(left) == as_text(right)


def inventory(root):
    if not root.is_dir():
        raise ValueError
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def mount(folder, profile):
    cfg = read(folder / "app.json")
    # Select paths only from the known good manifest, never from candidate strings.
    for name in read(ORIGINAL / "app.json")["profiles"][profile]:
        patch = read(folder / name)
        if not isinstance(patch, list):
            raise ValueError
        for step in patch:
            if (set(step) != {"op", "path", "value"} or step["op"] != "replace"
                    or not step["path"].startswith("/")):
                raise ValueError
            parent = cfg
            parts = step["path"].split("/")[1:]
            for i, raw in enumerate(parts):
                name = raw.replace("~1", "/").replace("~0", "~")
                if isinstance(parent, list):
                    if not name.isascii() or not name.isdecimal() or str(int(name)) != name:
                        raise ValueError
                    name = int(name)
                value = parent[name]
                if i == len(parts) - 1:
                    parent[name] = step["value"]
                parent = value
    return cfg


def check_profile(folder, profile):
    cfg = mount(folder, profile)
    old = mount(ORIGINAL, profile)
    # Exercise imports with missing, legacy-only, mixed and explicitly cleared values.
    decoder = cfg["codec"]["inspection"]["read"]
    aliases = ["outcome"] + old["codec"]["inspection"]["read"]["status"]["from"]
    missing = object()
    for index, name in enumerate(aliases):
        for value in ("ok", None, ""):
            incoming = dict.fromkeys(aliases[index:], "hold")
            incoming[name] = value
            rule = decoder["outcome"]
            found = next((incoming[k] for k in rule["from"] if k in incoming and
                          (rule["mode"] == "present" or incoming[k] not in (None, ""))), missing)
            if found != value:
                return False

    # Undo the intended rename at the model boundary and compare every unaffected field.
    if type(cfg["revision"]) is not int or cfg["revision"] != 8:
        return False
    cfg["revision"] = old["revision"]
    form = cfg["forms"]["inspection"]
    codec = cfg["codec"]["inspection"]
    if decoder["outcome"] != {"from": aliases, "mode": "present"}:
        return False
    for fields in [form["fields"], form["initial"], decoder, codec["send"]["v2"]]:
        if "status" in fields or "outcome" not in fields:
            return False
        fields["status"] = fields.pop("outcome")
    decoder["status"] = old["codec"]["inspection"]["read"]["status"]

    def restore(value):
        if value == "status":
            raise ValueError
        return "status" if value == "outcome" else value

    form["sort"] = [restore(v) for v in form["sort"]]
    for cond in form["constraints"]:
        for attr in ("if", "require"):
            cond[attr] = restore(cond[attr])
    for mapping in [*codec["send"].values(), cfg["index"]["inspection/by-status"]["projection"]]:
        for field in mapping:
            mapping[field] = restore(mapping[field])
    return same(cfg, old)


def layout(folder, name, migrate):
    source = (folder / name).read_text(encoding="utf-8-sig")
    if "<!DOCTYPE" in source:
        raise ValueError

    widgets = read(folder / "widgets.json")

    def visit(node, form, stack):
        attrs = dict(node.attrib)
        if node.tag == "use":
            attrs.setdefault("bind", widgets[attrs["widget"]]["defaultField"])
        if node.tag == "screen":
            form = attrs["form"]
        for field in ("bind", "when"):
            if field not in attrs:
                continue
            path, trail = attrs[field], stack
            if path.startswith("/"):
                trail, path = (), path[1:]
            while path.startswith("../"):
                if not trail:
                    raise ValueError
                path, trail = path[3:], trail[:-1]
            if migrate and not trail and form == "inspection" and path == "status":
                path = "outcome"
            attrs[field] = (trail, path)
        if node.tag == "repeat":
            trail, key = attrs["bind"]
            stack = trail + (key,)
        children = [visit(child, form, stack) for child in node]
        return node.tag, attrs, (node.text or "").strip(), (node.tail or "").strip(), children

    return visit(ET.fromstring(source), None, ())


def reports(folder):
    with (folder / "reports.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def check_reports(folder):
    expected = reports(ORIGINAL)
    expected[2][1] = "outcome"
    return reports(folder) == expected and same(read(folder / "messages.json"), read(ORIGINAL / "messages.json"))


def check_drafts(folder):
    expected = read(ORIGINAL / "data/drafts.json")
    # Input-specific oracle includes null, empty, and an absent key.
    replacements = {"V1": "ok", "V2": None, "V3": "", "V6": None, "V7": "status"}
    for record in expected:
        if record["id"] in replacements:
            record["body"].pop("status")
            record["body"]["outcome"] = replacements[record["id"]]
    return same(read(folder / "data/drafts.json"), expected)


def check_queue(folder):
    expected = read(ORIGINAL / "data/queue.json")
    changes = {
        "e1": ({"outcome": "hold", "items": [{"label": "new", "status": "ok"}]}, []),
        "e2": ({"outcome": ""}, ["items"]),
        "e4": ({"origin": {"status": "open"}}, ["outcome"]),
        "e5": ({"asset": "eq7r"}, ["outcome"]),
        "e6": ({"outcome": None}, []),
        "e8": ({"outcome": None}, []),
        "e9": ({"outcome": ""}, []),
    }
    for event in expected:
        if event["id"] in changes:
            event["set"], event["remove"] = changes[event["id"]]
    return same(read(folder / "data/queue.json"), expected)


def check_search(folder):
    objects = {r["id"]: r for r in read(folder / "data/drafts.json")}
    for event in read(folder / "data/queue.json"):
        if event["kind"] == "edit":
            body = objects[event["record"]]["body"]
            for name in event["remove"]:
                body.pop(name, None)
            body.update(event["set"])
    actual = {}
    for name, rule in read(folder / "app.json")["index"].items():
        actual[name] = {}
        for key, doc in objects.items():
            if rule["source"] != doc["form"]:
                continue
            fields = actual[name][key] = {}
            for column, path in rule["projection"].items():
                value = doc["body"]
                try:
                    for token in path.split("."):
                        value = value[token]
                except KeyError:
                    continue
                fields[column] = value
    expected = {
        "inspection/by-status": {
            "V1": {"code": "eq7r", "sourceFlag": "hold"},
            "V2": {"code": "eq3", "status": None},
            "V3": {"code": "eq9", "sourceFlag": "open"},
            "V4": {"code": "eq5", "status": None},
            "V6": {"code": "eq8", "status": None, "sourceFlag": ""},
            "V7": {"code": "eq2", "status": ""},
        },
        "handover/by-status": {"V5": {"sourceFlag": "ok", "status": ""}},
    }
    return same(actual, expected) and same(read(folder / "data/search.json"), expected)


def grade(workspace):
    folder = workspace / "out/kit"
    checks = []

    def check(name, description, test):
        try:
            success = bool(test())
        except (ValueError, OSError, TypeError, IndexError, KeyError, AttributeError, RecursionError,
                csv.Error, ET.ParseError):
            success = False
        checks.append({"id": name, "passed": success, "detail": description})

    check("package", "完整文件清单和共享组件定义", lambda: inventory(folder) == inventory(ORIGINAL)
          and same(read(folder / "widgets.json"), read(ORIGINAL / "widgets.json")))
    check("standard", "标准版模型、读写兼容性与其他配置", lambda: check_profile(folder, "standard"))
    check("depot", "站场覆盖配置与别名优先级", lambda: check_profile(folder, "depot"))
    check("offline", "站场离线回退配置、显式清空与旧网关兼容", lambda: check_profile(folder, "depot-offline"))
    for name in ("wide", "pocket"):
        view = "views/" + name + ".xml"
        check(name, name + " 页面引用、嵌套作用域和原有属性",
              lambda: layout(folder, view, False) == layout(ORIGINAL, view, True))
    check("reports", "外部报表列与文案字典", lambda: check_reports(folder))
    check("drafts", "草稿字段迁移、缺失与显式空值", lambda: check_drafts(folder))
    check("queue", "队列中的编辑、删除、封存回执和顺序", lambda: check_queue(folder))
    check("search", "重放全部待发编辑，核验离线启动索引", lambda: check_search(folder))
    return checks


if __name__ == "__main__":
    checks = grade(Path(sys.argv[1]))
    passed = all(item["passed"] for item in checks)
    print(json.dumps({"passed": passed, "checks": checks}))
    sys.exit(0 if passed else 1)
