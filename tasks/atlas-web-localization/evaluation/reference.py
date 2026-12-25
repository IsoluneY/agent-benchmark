"""Instantiate the components and choose one globally fair keyboard layout."""
import copy
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


X = "{http://www.w3.org/1999/xhtml}"
ET.register_namespace("", X[1:-1])


def read_table(path, sep):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))


def layout(rows, slots):
    active = {(s["code"], field) for s in slots if s["mode"] != "closed"
              for field in ("qty", "tour", "memo") if field != "tour" or s["mode"] != "self"}
    options = [r for r in rows if (r["slot"], r["field"]) in active]
    best = (float("inf"), float("inf"))
    answer = {}
    selected = {}

    def choose(idx, used, w, e):
        nonlocal best, answer
        if (max(w, e), w + e) >= best:
            return
        if idx == len(options):
            best = max(w, e), w + e
            answer = selected.copy()
            return
        r = options[idx]
        for rank, letter in enumerate(r["preferences"]):
            if letter not in used:
                selected[r["slot"], r["field"]] = letter
                choose(idx + 1, used | {letter}, w + rank * int(r["weekday"]), e + rank * int(r["weekend"]))

    choose(0, set("svhq"), 0, 0)
    if not answer:
        raise ValueError("no layout")
    return answer


def solve(workspace):
    inputs = workspace / "inputs"
    slots = sorted(json.loads((inputs / "slots.json").read_text(encoding="utf-8")), key=lambda s: s["order"])
    by_id = {s["code"]: s for s in slots}
    by_id["S8"]["time"] = "15:15"
    by_id["N2"]["memo"] = "FR-CA & QC"
    keys = layout(read_table(inputs / "keypad.csv", ","), slots)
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
                if (code, name) in keys:
                    e.set("accesskey", keys[code, name])
            for attr in ("id", "for", "aria-labelledby", "aria-describedby"):
                if attr in e.attrib:
                    e.set(attr, " ".join(ids.get(v, v) for v in e.get(attr).split()))
            if "href" in e.attrib:
                e.set("href", "#" + ids[e.get("href")[1:]])
        container.append(row)
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    ET.ElementTree(root).write(out / "booking.xhtml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
