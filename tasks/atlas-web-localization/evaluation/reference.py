"""Repair the signed sheet in place, putting service overrides on their buttons."""
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


X = "{http://www.w3.org/1999/xhtml}"
ET.register_namespace("", X[1:-1])


def solve(workspace):
    src = workspace / "inputs"
    sheet = ET.parse(src / "shell.xhtml")
    lookup = {node.get("id"): node for node in sheet.iter() if node.get("id")}
    channels = {"r": "reserve", "w": "wait", "n": "news"}
    paths = {"reserve": "/fr/book", "wait": "/fr/wait", "news": "/fr/news"}
    for channel, path in paths.items():
        form = lookup[channel]
        form.set("method", "post")
        form.set("action", path)
        form.attrib.pop("novalidate", None)

    for node in sheet.iter():
        if node.tag not in (X + "input", X + "select"):
            continue
        if node.get("name") == "ticket":
            owner = channels[node.get("value")[0].lower()]
        elif node.get("id") == "places":
            owner = "reserve"
        elif node.get("id") == "code":
            owner = "wait"
        elif node.get("id"):
            owner = channels[node.get("id")[0]]
        else:
            continue
        node.set("form", owner)
    for group in sheet.iter():
        for label, control in zip(group, list(group)[1:]):
            if label.tag == X + "label":
                label.set("for", control.get("id"))
    for prefix, link in zip(channels, sheet.iter(X + "a"), strict=True):
        link.set("href", "#" + prefix + "-mail")
        lookup[prefix + "-mail"].set("aria-describedby", prefix + "-help privacy")

    with (src / "notices.csv").open(encoding="utf-8", newline="") as file:
        routes = {row["button"]: row for row in csv.DictReader(file)}
    for button in sheet.iter(X + "button"):
        if button.text not in routes:
            # A retired submitter would intercept Return even though its panel is disabled.
            button.set("type", "button")
            continue
        row = routes[button.text]
        channel = row["business"]
        button.set("form", channel)
        button.set("type", row["event"])
        for attr in ("formmethod", "formaction", "formnovalidate"):
            button.attrib.pop(attr, None)
        if row["event"] == "submit":
            if paths[channel] != row["path"]:
                button.set("formaction", row["path"])
            if row["method"] != "POST":
                button.set("formmethod", row["method"].lower())
            if row["check_required"] == "no":
                button.set("formnovalidate", "formnovalidate")
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    sheet.write(out / "booking.xhtml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
