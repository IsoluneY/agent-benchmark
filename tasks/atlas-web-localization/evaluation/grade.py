"""Verify the approved tree and replay submissions. No candidate script is run."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from browser import Page, X


SOURCE = Path(__file__).resolve().parents[1] / "inputs/shell.xhtml"
LABELS = {
    "signed": "界面、字段、文案及可修改范围",
    "navigation": "业务导航、点按标签及邮箱提示语的引用关系",
    "direct": "直接点击五个业务入口的路由及初始有序字段",
    "edits": "独立编辑、单选组、重复字段与跨表单归属",
    "validation": "单独清空每项必填值后的正常提交与免校验分支",
    "reset": "各自的重置操作只恢复本业务，包括外部控件",
    "implicit": "三处邮箱使用回车时的默认动作",
}
CHANNELS = {"r": "reserve", "w": "wait", "n": "news"}
BUTTONS = {
    "save": ("r", "POST", "/fr/drafts", "keep", False),
    "confirm": ("r", "POST", "/fr/book", "confirm", True),
    "join": ("w", "POST", "/fr/wait", "join", True),
    "preview": ("w", "GET", "/fr/wait/preview", "preview", False),
    "enrol": ("n", "POST", "/fr/news", "subscribe", True),
}
CHANGES = {
    "r-mail": "group@example.org", "w-mail": "queue@example.org", "n-mail": "news@example.org",
    "places": "1", "w-en": True, "r-remind": True, "w-remind": True, "w-copy": False,
}


def signed(actual):
    expected = ET.parse(SOURCE).getroot()
    approved = {
        X + "form": {"action", "method", "novalidate"},
        X + "input": {"form"}, X + "select": {"form"},
        X + "button": {"form", "type", "formaction", "formmethod", "formnovalidate"},
        X + "a": {"href"}, X + "label": {"for"},
    }
    if len(list(expected.iter())) != len(list(actual.iter())):
        return False
    for a, b in zip(actual.iter(), expected.iter()):
        if (a.tag != b.tag or len(a) != len(b)
                or (a.text or "").strip() != (b.text or "").strip() or (a.tail or "").strip()):
            return False
        editable = approved.get(b.tag, set())
        if b.get("type") == "email":
            editable = editable | {"aria-describedby"}
        for key in (a.attrib.keys() | b.attrib.keys()) - editable:
            if a.get(key) != b.get(key):
                return False
        if "form" in a.attrib and a.get("form") not in CHANNELS.values():
            return False
        if a.tag == X + "button" and a.get("type", "submit").lower() not in {"submit", "reset", "button"}:
            return False
        for name in ("novalidate", "formnovalidate"):
            if a.get(name, "") not in {"", name}:
                return False
        for name in ("action", "formaction"):
            if (name in a.attrib and a.tag in {X + "form", X + "button"}
                    and a.get(name) not in {record[2] for record in BUTTONS.values()}):
                return False
        for name in ("method", "formmethod"):
            if a.get(name, "get").lower() not in {"get", "post"}:
                return False
    return True


def references(root, page):
    linked = [link.get("href") for link in root.iter(X + "a")]
    labels = [label.get("for") for label in root.iter(X + "label")]
    wanted = ["r-mail", "w-mail", "n-mail", "places", "code",
              "r-fr", "r-en", "w-fr", "w-en", "n-fr", "n-en",
              "r-copy", "w-copy", "n-copy", "r-remind", "w-remind"]
    return (linked == ["#r-mail", "#w-mail", "#n-mail"] and labels == wanted and all(
        page.ids[c + "-mail"].get("aria-describedby", "").split() == [c + "-help", "privacy"]
        for c in CHANNELS))


def wire(button, changes):
    """Independent service-side receipts, with no dependence on the submitted DOM."""
    c, method, path, action, required = BUTTONS[button]
    address = changes.get(c + "-mail", "accueil@example.org")
    if required and not address:
        return None
    pairs = [("ticket", c.upper() + "-6")]
    if button in {"save", "confirm", "join"}:
        pairs.append(("action", action))
    pairs.append(("email", address))
    if c == "r":
        pairs.append(("places", changes.get("places", "2")))
    if c == "w":
        pairs.append(("code", "W-2"))
    pairs.append(("lang", "en" if changes.get(c + "-en") else "fr"))
    if button in {"preview", "enrol"}:
        pairs.append(("action", action))
    if changes.get(c + "-copy", True):
        pairs.append(("option", "copy"))
    if c != "n" and changes.get(c + "-remind"):
        pairs.append(("option", "remind"))
    return CHANNELS[c], method, path, pairs


def exercise(root, changes, reset=None):
    page = Page(root)
    expected = dict(changes)
    for field, value in changes.items():
        page.edit(field, value)
    if reset:
        if page.click("clear-" + reset) != ("reset", CHANNELS[reset]):
            return False
        expected = {k: v for k, v in expected.items()
                    if not k.startswith(reset + "-") and not (reset == "r" and k == "places")}
    return all(page.click(button) == wire(button, expected) for button in BUTTONS)


def grade(workspace):
    result = dict.fromkeys(LABELS, False)
    try:
        data = (workspace / "out/booking.xhtml").read_text(encoding="utf-8-sig")
        if "<!DOCTYPE" in data:
            return result
        root = ET.fromstring(data)
        result["signed"] = signed(root)
        if not result["signed"]:
            return result
        page = Page(root)
        result["navigation"] = references(root, page)
        result["direct"] = exercise(root, {})
        probes = [CHANGES, {"r-remind": True}, {"w-remind": True}]
        for c in CHANNELS:
            probes.extend([{c + "-en": True}, {c + "-copy": False}, {c + "-mail": "test@example.org"}])
        result["edits"] = all(exercise(root, edits) for edits in probes)
        result["validation"] = all(exercise(root, {c + "-mail": ""}) for c in CHANNELS)
        result["reset"] = all(exercise(root, CHANGES, c) for c in CHANNELS)
        result["implicit"] = [page.enter(c + "-mail") for c in CHANNELS] == ["save", "join", "enrol"]
    except (OSError, ET.ParseError, ValueError, KeyError, TypeError, RecursionError, StopIteration):
        pass
    return result


if __name__ == "__main__":
    result = grade(Path(sys.argv[1]))
    checks = [dict(id=k, passed=ok, detail=LABELS[k]) for k, ok in result.items()]
    passed = all(result.values())
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
