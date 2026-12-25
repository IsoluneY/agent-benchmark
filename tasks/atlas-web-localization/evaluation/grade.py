"""Read the XHTML as data. Never load the page in a browser or execute page contents."""
import copy
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


INPUTS = Path(__file__).resolve().parents[1] / "inputs"
X = "{http://www.w3.org/1999/xhtml}"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"
IDS = ("S2", "W1", "N8", "N2", "S8")
# Proof sheet independently transcribed from the final memo and language catalog.
COPY = [
    ("Maquettes à 09:30 (S2)", "À 09:30, salle Maquettes.", "Facultatif"),
    ("Rivière à 10:45 — complet", "Les réservations de 10:45 sont closes.", "Facultatif"),
    ("Minéraux à 12:30 (N8)", "Accueil à 12:30 — galerie Minéraux.", "Facultatif"),
    ("Herbier à 13:30 (N2)", "Visite libre uniquement à 13:30.", None),
    ("Maquettes — dernière séance à 15:15", "À 15:15, salle Maquettes.",
     "Indication pour la dernière séance"),
]
STATES = [("2", True, "A & B"), ("1", False, "Rappel"), ("1", False, ""),
          ("0", False, "FR-CA & QC"), ("1", True, "")]
BOOL = {"disabled", "readonly", "checked", "selected"}
REFS = {"id", "for", "href", "aria-labelledby", "aria-describedby"}
CONTENT = {"placeholder", "data-msg", "data-ph", "lang", LANG}
CONTROLS = {"name", "value", "form", "action", "method", "type"} | BOOL
LABELS = {
    "structure": "静态页面的层次、控件顺序、样式和命名空间",
    "language": "终校法语文案、作用域回退、空属性及场次占位符",
    "references": "局部 ID、标签、片段及无障碍引用的范围和顺序",
    "state": "服务端字段、默认值、选项、只读和禁用状态",
    "submission": "两种交互下提交的有序字段，包括禁用行首个 legend 和表单外的副本选项",
    "domain": "可用控件均有合规且互异的键，禁用控件无键",
    "accelerators": "工作日与周末共用的键位表达到两级最优",
}


def prototype():
    root = ET.parse(INPUTS / "shell.xhtml").getroot()
    root.set("lang", "fr-CA")
    root.set(LANG, "fr-CA")
    head, body = root
    head[0].text = body[0].text = "Réserver une visite"
    body[1].text = "Choisissez vos séances et vérifiez les places."
    form = body[2]
    form[0].set("value", "fr-CA")
    form[2].text, form[3].text = "Enregistrer", "Valider"
    body[4].text = "Recevoir une copie par courriel"
    template = ET.parse(INPUTS / "row.xhtml").getroot()
    for code, labels, values in zip(IDS, COPY, STATES):
        row = copy.deepcopy(template)
        form[1].append(row)
        legend, note, quantity, select, tour, guide, remarks, memo, link = row
        row.attrib.update(id=f"{code}-slot", **{"aria-describedby": f"hint {code}-note"})
        legend[0].set("value", code)
        legend[1].set("id", f"{code}-caption")
        note.set("id", f"{code}-note")
        legend[1].text, note.text, placeholder = labels
        quantity.text = "Nombre de places" if code in {"W1", "N2"} else "Places disponibles"
        quantity.attrib.update(id=f"{code}-qty-title", **{"for": f"{code}-qty"})
        select.attrib = {"id": f"{code}-qty", "name": f"visits[{code}][qty]",
                         "aria-labelledby": f"{code}-caption {code}-qty-title",
                         "aria-describedby": f"{code}-note hint"}
        select[0].text = "Aucune"
        select[0].attrib.pop("selected")
        select[int(values[0])].set("selected", "selected")
        tour.attrib.update(id=f"{code}-tour", name=f"visits[{code}][tour]",
                           **{"aria-describedby": f"{code}-note"})
        if values[1]:
            tour.set("checked", "checked")
        guide.set("for", f"{code}-tour")
        guide.text = "Guide indisponible" if code == "N2" else "Visite guidée"
        remarks.attrib = {"id": f"{code}-memo-title", "for": f"{code}-memo"}
        remarks.text = "Remarques"
        memo.attrib = {"id": f"{code}-memo", "name": f"visits[{code}][memo]", "type": "text",
                       "value": values[2], "aria-labelledby": f"{code}-caption {code}-memo-title"}
        if placeholder:
            memo.set("placeholder", placeholder)
        link.set("href", f"#{code}-qty")
        link.text = "Retour aux places"
        if code == "W1":
            row.set("disabled", "disabled")
        if code == "N2":
            tour.set("disabled", "disabled")
            memo.set("readonly", "readonly")
    for node in root.iter():
        node.attrib.pop("data-msg", None)
        node.attrib.pop("data-ph", None)
    return root


def normalized(node, attrs):
    out = {k: v for k, v in node.attrib.items() if k in attrs}
    for key in attrs & BOOL:
        if out.get(key) == "":
            out[key] = key
    for key in ("aria-labelledby", "aria-describedby"):
        if key in out:
            out[key] = " ".join(out[key].split())
    return out


def compare(root, verdict):
    expected = list(prototype().iter())
    actual = list(root.iter())
    if len(actual) != len(expected):
        return
    pairs = list(zip(actual, expected))
    verdict["structure"] = all(
        a.tag == b.tag and len(a) == len(b) and not (a.tail or "").strip()
        and not (a.attrib.keys() - (REFS | CONTENT | CONTROLS | {"accesskey"}))
        and (a.tag != X + "style" or (a.text or "").strip() == b.text) for a, b in pairs)
    verdict["language"] = all(
        normalized(a, CONTENT) == normalized(b, CONTENT)
        and (a.tag == X + "style" or (a.text or "").strip() == (b.text or "").strip()) for a, b in pairs)
    verdict["references"] = all(normalized(a, REFS) == normalized(b, REFS) for a, b in pairs)
    verdict["state"] = all(normalized(a, CONTROLS) == normalized(b, CONTROLS) for a, b in pairs)


def submit(root, action, edits):
    sent = []

    def visit(node, form=None, disabled=False):
        tag = node.tag
        if tag == X + "form":
            form = node.get("id")
        if tag == X + "fieldset":
            legend = node.find(X + "legend")
            for child in node:
                visit(child, form, disabled or ("disabled" in node.attrib and child is not legend))
            return
        if tag in {X + "select", X + "input", X + "button"}:
            if disabled or node.get("form", form) != "booking" or "disabled" in node.attrib:
                return
            name, element_id = node.get("name"), node.get("id")
            if not name:
                return
            value = node.get("value")
            if tag == X + "button" and element_id != action:
                return
            if tag == X + "select":
                selected = next((e for e in node if "selected" in e.attrib), node[0])
                value = edits.get(element_id, selected.get("value"))
                if value not in [e.get("value") for e in node]:
                    return
            elif node.get("type") == "checkbox":
                if not edits.get(element_id, "checked" in node.attrib):
                    return
            elif node.get("type") == "text" and "readonly" not in node.attrib:
                value = edits.get(element_id, value)
            sent.append((name, value))
        for child in node:
            visit(child, form, disabled)
    visit(root)
    return sent


def submissions(root):
    changed = {"copy": False, "S2-tour": False, "N8-tour": True, "S8-qty": "0", "S8-memo": "A&B",
               "W1-tour": True, "N2-tour": True, "N2-memo": "ignored"}
    for action, edits in (("send", {}), ("save", changed)):
        goal = [("locale", "fr-CA")]
        for code, (qty, guided, memo) in zip(IDS, STATES):
            goal.append(("offer", code))
            if code == "W1":
                continue
            prefix = f"visits[{code}]"
            goal.append((prefix + "[qty]", "0" if edits and code == "S8" else qty))
            guided = code in {"S8", "N8"} if edits else guided
            if guided:
                goal.append((prefix + "[tour]", "guide"))
            goal.append((prefix + "[memo]", "A&B" if edits and code == "S8" else memo))
        goal.append(("action", action))
        if not edits:
            goal.append(("copy", "yes"))
        if submit(root, action, edits) != goal:
            return False
    return True


def keyboard(root, verdict):
    with (INPUTS / "keypad.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["slot"] != "W1"
                and (r["slot"], r["field"]) != ("N2", "tour")]
    keys = [(n.get("id"), n.get("accesskey")) for n in root.iter() if "accesskey" in n.attrib]
    by_id = dict(keys)
    if len(keys) != len(rows) + 2 or by_id.get("save") != "s" or by_id.get("send") != "v":
        return
    used = set("svhq")
    w = e = 0
    for r in rows:
        letter = by_id.get(r["slot"] + "-" + r["field"], "")
        if len(letter) != 1 or letter in used or letter not in r["preferences"]:
            return
        used.add(letter)
        rank = r["preferences"].index(letter)
        w += rank * int(r["weekday"])
        e += rank * int(r["weekend"])
    verdict["domain"] = True
    # Enumerate every complete assignment, including ties on the primary objective.
    feasible = [(0, 0, "svhq")]
    for row in rows:
        weekday, weekend = int(row["weekday"]), int(row["weekend"])
        feasible = [(a + i * weekday, b + i * weekend, taken + key)
                    for a, b, taken in feasible
                    for i, key in enumerate(row["preferences"]) if key not in taken]
    optimum = min((max(a, b), a + b) for a, b, _ in feasible)
    verdict["accelerators"] = (max(w, e), w + e) == optimum


def grade(workspace):
    verdict = dict.fromkeys(LABELS, False)
    try:
        raw = (workspace / "out/booking.xhtml").read_text(encoding="utf-8-sig")
        if "<!DOCTYPE" in raw:
            return verdict
        doc = ET.fromstring(raw)
        compare(doc, verdict)
        keyboard(doc, verdict)
        verdict["submission"] = submissions(doc)
    except (ET.ParseError, OSError, ValueError, RecursionError, IndexError):
        pass
    return verdict


if __name__ == "__main__":
    verdict = grade(Path(sys.argv[1]))
    checks = [dict(id=k, passed=ok, detail=LABELS[k]) for k, ok in verdict.items()]
    passed = all(verdict.values())
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
