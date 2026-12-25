"""Small read-only model for the form behavior documented in inputs/browser.md."""
X = "{http://www.w3.org/1999/xhtml}"


class Page:
    def __init__(self, root):
        self.ids = {node.get("id"): node for node in root.iter() if "id" in node.attrib}
        self.owner = {}
        self.disabled = set()
        self.origin = {}
        self.visit(root, None, False)
        self.values = dict(self.origin)

    def visit(self, node, form, blocked):
        if node.tag == X + "form":
            form = node.get("id")
        if node.tag == X + "fieldset":
            first = node.find(X + "legend")
            for child in node:
                self.visit(child, form, blocked or ("disabled" in node.attrib and child is not first))
            return
        if node.tag in (X + "input", X + "button", X + "select"):
            self.owner[node] = node.get("form", form)
            if blocked or "disabled" in node.attrib:
                self.disabled.add(node)
            if node.get("type") in {"checkbox", "radio"}:
                self.origin[node] = "checked" in node.attrib
            elif node.tag == X + "select":
                self.origin[node] = next(option.get("value") for option in node if "selected" in option.attrib)
            elif node.tag == X + "input":
                self.origin[node] = node.get("value", "")
        for child in node:
            self.visit(child, form, blocked)

    def edit(self, field, value):
        node = self.ids[field]
        if node in self.disabled or "readonly" in node.attrib:
            return
        if node.get("type") == "radio":
            for other in self.values:
                if (self.owner[other] == self.owner[node] and other.get("name") == node.get("name")
                        and other.get("type") == "radio"):
                    self.values[other] = False
        self.values[node] = value

    def enter(self, field):
        owner = self.owner[self.ids[field]]
        for node, channel in self.owner.items():
            if (channel == owner and node.tag == X + "button"
                    and node.get("type", "submit").lower() == "submit"):
                return None if node in self.disabled else node.get("id")
        return None

    def click(self, button):
        trigger = self.ids[button]
        channel = self.owner[trigger]
        if trigger in self.disabled or not channel:
            return None
        form = self.ids[channel]
        controls = [n for n in self.owner if self.owner[n] == channel and n not in self.disabled]
        kind = trigger.get("type", "submit").lower()
        if kind == "reset":
            for node in controls:
                if node in self.origin:
                    self.values[node] = self.origin[node]
            return "reset", channel
        if kind != "submit":
            return None
        if "novalidate" not in form.attrib and "formnovalidate" not in trigger.attrib:
            if any("required" in n.attrib and not self.values[n] for n in controls):
                return None
        method = trigger.get("formmethod", form.get("method", "get")).upper()
        path = trigger.get("formaction", form.get("action"))
        fields = []
        for node in controls:
            name = node.get("name")
            if not name:
                continue
            if node.tag == X + "button":
                if node is not trigger:
                    continue
                value = node.get("value")
            elif node.get("type") in {"checkbox", "radio"}:
                if not self.values[node]:
                    continue
                value = node.get("value")
            else:
                value = self.values[node]
            fields.append((name, value))
        return channel, method, path, fields
