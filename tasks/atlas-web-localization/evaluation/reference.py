"""Instantiate the components and replay the session on the compiled relay."""
import copy
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from synthesize import build


X = "{http://www.w3.org/1999/xhtml}"
ET.register_namespace("", X[1:-1])


def read_table(path, sep):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))


def replay(slots, relay, events):
    node = relay["states"][relay["start"]]
    focus, balance = "S2-qty", 4
    fields = {"copy": True}
    for row in slots:
        code = row["code"]
        fields[code + "-qty"] = str(row["qty"])
        fields[code + "-tour"] = row["tour"]
        fields[code + "-memo"] = row["memo"]
    history = []
    for op, arg in events:
        mapping = node["bind"]
        if op == "focus" and (arg == "copy" or arg in mapping):
            focus = arg
        elif op == "key":
            focus = next((k for k, c in mapping.items() if c == arg), focus)
        elif op == "move":
            node = relay["states"][node["to"][arg]]
            after = node["bind"]
            changed = sum(mapping[k] != after[k] for k in mapping.keys() & after.keys())
            balance = min(4, balance - changed + 1)
            if focus != "copy" and focus not in after:
                focus = focus.split("-")[0] + "-qty"
        elif op == "edit" and focus != "N2-memo":
            if type(arg) is type(fields[focus]) and (not focus.endswith("-qty") or arg in ("0", "1", "2")):
                fields[focus] = arg
        elif op == "post":
            payload = [["locale", "fr-CA"]]
            for row in slots:
                code = row["code"]
                payload.append(["offer", code])
                for name in ("qty", "tour", "memo"):
                    field = code + "-" + name
                    if field not in mapping or fields[field] is False:
                        continue
                    value = "guide" if name == "tour" else fields[field]
                    payload.append([f"visits[{code}][{name}]", value])
            payload.append(["action", arg])
            if fields["copy"]:
                payload.append(["copy", "yes"])
            history.append({"focus": focus, "credits": balance, "post": payload})
    return history


def solve(workspace):
    inputs = workspace / "inputs"
    slots = sorted(json.loads((inputs / "slots.json").read_text(encoding="utf-8")), key=lambda s: s["order"])
    by_id = {s["code"]: s for s in slots}
    by_id["S8"]["time"] = "15:15"
    by_id["N2"]["memo"] = "FR-CA & QC"
    stations = json.loads((inputs / "stations.json").read_text(encoding="utf-8"))
    events = json.loads((inputs / "session.json").read_text(encoding="utf-8"))
    relay = build(read_table(inputs / "keypad.csv", ","), slots, stations)
    keys = relay["states"][relay["start"]]["bind"]
    catalog = {(r["scope"], r["locale"], r["key"]): r for r in read_table(inputs / "catalog.tsv", "\t")
               if r["status"] != "draft"}

    def translate(node, slot):
        scopes = [slot["code"], slot["mode"], "row", "all"] if slot else ["all"]
        for attr in ("data-msg", "data-ph"):
            key = node.attrib.pop(attr, None)
            if key is None:
                continue
            r = next(catalog[s, lang, key] for s in scopes for lang in ("fr-CA", "fr")
                     if (s, lang, key) in catalog)
            if r["status"] == "clear":
                del node.attrib["placeholder"]
            elif attr == "data-ph":
                node.set("placeholder", r["text"].format(**slot))
            else:
                node.text = r["text"].format(**slot)

    root = ET.parse(inputs / "shell.xhtml").getroot()
    root.set("lang", "fr-CA")
    root.set("{http://www.w3.org/XML/1998/namespace}lang", "fr-CA")
    root.find(".//*[@name='locale']").set("value", "fr-CA")
    for e in root.iter():
        translate(e, {})
    container = root.find(".//*[@id='slots']")
    template = ET.parse(inputs / "row.xhtml").getroot()
    template.find("*[@for='memo']").set("id", "memo-title")
    for slot in slots:
        code = slot["code"]
        row = copy.deepcopy(template)
        if slot["mode"] == "closed":
            row.set("disabled", "disabled")
        if slot["mode"] == "self":
            row.find("*[@id='tour']").set("disabled", "disabled")
        if slot["tour"]:
            row.find("*[@id='tour']").set("checked", "checked")
        if code == "N2":
            row.find("*[@id='memo']").set("readonly", "readonly")
        row.find("*[@id='memo']").set("value", slot["memo"])
        row.find(".//*[@name='offer']").set("value", code)
        for option in row.iter(X + "option"):
            option.attrib.pop("selected", None)
            if option.get("value") == str(slot["qty"]):
                option.set("selected", "selected")
        ids = {e.get("id"): code + "-" + e.get("id") for e in row.iter() if "id" in e.attrib}
        for e in row.iter():
            translate(e, slot)
            name = e.get("name")
            if name in {"tour", "qty", "memo"}:
                e.set("name", f"visits[{code}][{name}]")
                if code + "-" + name in keys:
                    e.set("accesskey", keys[code + "-" + name])
            for attr in ("id", "for", "aria-labelledby", "aria-describedby"):
                if attr in e.attrib:
                    e.set(attr, " ".join(ids.get(v, v) for v in e.get(attr).split()))
            if "href" in e.attrib:
                e.set("href", "#" + ids[e.get("href")[1:]])
        container.append(row)
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    for file, data in [("relay", relay), ("history", replay(slots, relay, events))]:
        (out / f"{file}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    ET.ElementTree(root).write(out / "booking.xhtml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
