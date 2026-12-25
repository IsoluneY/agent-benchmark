"""Read the XHTML as data. Never load the page in a browser or execute page contents."""
import copy
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from certify import ROWS, STATIONS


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
    "domain": "各站绑定合法且覆盖恰好全部启用字段，首页绑定和启动节点一致",
    "routes": "状态图覆盖全部去向，无悬空边或不可达节点",
    "locks": "每跳最多改三键，任何相邻两跳的改键字段不重复",
    "credits": "任意转接历史下均有足够额度且按交接顺序扣减和回充",
    "fairness": "最坏站点损失及启动节点总损失均最优",
    "history": "真实页面控件、热键、焦点、托管及草稿回放产生正确提交记录",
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


def submit(root, action, edits, host=None):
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
            if not name or (host is not None and host == element_id):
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


def unique(items):
    result = dict(items)
    if len(items) != len(result):
        raise ValueError("duplicate JSON key")
    return result


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def losses(station, keys):
    rules = STATIONS[station]
    if set(keys) != set(ROWS) - {rules["host"]}:
        return
    used = set("svhq" + rules["blocked"])
    w = e = 0
    for field, key in keys.items():
        row = ROWS[field]
        if not isinstance(key, str) or len(key) != 1 or key in used or key not in row["preferences"]:
            return
        used.add(key)
        rank = row["preferences"].index(key)
        w += rank * int(row["weekday"])
        e += rank * int(row["weekend"])
    return w, e


def delta(a, b):
    return frozenset(f for f in a["bind"] if f in b["bind"] and a["bind"][f] != b["bind"][f])


def verify_graph(page, graph, verdict):
    start, states = graph["start"], graph["states"]
    if states[start]["station"] != "desk" or not isinstance(states, dict):
        return
    costs = {}
    edges = {}
    for name, state in states.items():
        station, routes = state["station"], state["to"]
        if not name or not isinstance(routes, dict) or not isinstance(state["bind"], dict):
            return
        if routes.keys() != set(STATIONS[station]["to"]):
            return
        edges[name] = []
        for dest, label in routes.items():
            if states[label]["station"] != dest:
                return
            edges[name].append((label, delta(state, states[label])))
        costs[name] = losses(station, state["bind"])

    # At a join, explore each incoming lock mask and each possible balance separately.
    queue = [(start, 4, frozenset())]
    seen = set(queue)
    locked = credits = True
    for name, budget, previous in queue:
        for dest, movement in edges[name]:
            if len(movement) > 3 or previous & movement:
                locked = False
            left = budget - len(movement)
            if left < 0:
                credits = False
            follow = (dest, min(4, max(0, left) + 1), movement)
            if follow not in seen:
                seen.add(follow)
                queue.append(follow)
    if {x[0] for x in queue} != states.keys():
        return
    verdict.update(routes=True, locks=locked, credits=credits)
    if not all(costs.values()):
        return
    actual = [(e.get("id"), e.get("accesskey")) for e in page.iter() if "accesskey" in e.attrib]
    expected = {**states[start]["bind"], "save": "s", "send": "v"}
    verdict["domain"] = len(actual) == len(expected) and dict(actual) == expected
    # independently reproduced by certify.py using the finite product with credit levels
    verdict["fairness"] = max(map(max, costs.values())) == 366 and sum(costs[start]) == 504


def history(page, graph, observed):
    states = graph["states"]
    current = states[graph["start"]]
    controls = {node.get("id"): node for node in page.iter() if node.get("id")}
    edits = {}
    focus, balance = "S2-qty", 4
    if not isinstance(observed, list):
        return False
    idx = 0
    for op, arg in read(INPUTS / "session.json"):
        if op == "key":
            focus = next((f for f, key in current["bind"].items() if key == arg), focus)
        if op == "focus" and (arg in current["bind"] or arg == "copy"):
            focus = arg
        if op == "move":
            nxt = states[current["to"][arg]]
            balance = min(4, balance - len(delta(current, nxt)) + 1)
            current = nxt
            if STATIONS[current["station"]]["host"] == focus:
                focus = focus.split("-")[0] + "-qty"
        if op == "edit":
            node = controls[focus]
            if node.tag == X + "select" and arg in [e.get("value") for e in node]:
                edits[focus] = arg
            if node.get("type") == "checkbox" and isinstance(arg, bool):
                edits[focus] = arg
            if node.get("type") == "text" and isinstance(arg, str) and "readonly" not in node.attrib:
                edits[focus] = arg
        if op == "post":
            entry = observed[idx]
            idx += 1
            host = STATIONS[current["station"]]["host"]
            expected = [list(t) for t in submit(page, arg, edits, host)]
            if (type(entry["credits"]) is not int or entry["credits"] != balance
                    or entry["focus"] != focus or entry["post"] != expected):
                return False
    return len(observed) == idx


def grade(workspace):
    verdict = dict.fromkeys(LABELS, False)
    out = workspace / "out"
    try:
        raw = (out / "booking.xhtml").read_text(encoding="utf-8-sig")
        if "<!DOCTYPE" in raw:
            return verdict
        doc = ET.fromstring(raw)
        compare(doc, verdict)
        verdict["submission"] = submissions(doc)
        graph = read(out / "relay.json")
        verify_graph(doc, graph, verdict)
        if verdict["routes"]:
            verdict["history"] = history(doc, graph, read(out / "history.json"))
    except (ET.ParseError, OSError, ValueError, RecursionError, IndexError, KeyError, TypeError, AttributeError):
        pass
    return verdict


if __name__ == "__main__":
    verdict = grade(Path(sys.argv[1]))
    checks = [dict(id=k, passed=ok, detail=LABELS[k]) for k, ok in verdict.items()]
    passed = all(verdict.values())
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
