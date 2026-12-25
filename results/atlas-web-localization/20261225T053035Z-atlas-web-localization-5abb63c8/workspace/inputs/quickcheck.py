"""Basic smoke check: initial markup and three named click targets only."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def inspect(path):
    text = path.read_text(encoding="utf-8-sig")
    assert "<!DOCTYPE" not in text
    root = ET.fromstring(text)
    ids = [e.get("id") for e in root.iter() if "id" in e.attrib]
    assert len(ids) == len(set(ids)), "Duplicate ID"
    by_id = {e.get("id"): e for e in root.iter() if "id" in e.attrib}
    for button, channel, route in (("confirm", "reserve", "/fr/book"),
                                   ("join", "wait", "/fr/wait"), ("enrol", "news", "/fr/news")):
        node = by_id[button]
        form = by_id[channel]
        implicit = channel if node in form.iter() else None
        assert node.get("form", implicit) == channel, button
        assert node.get("formaction", form.get("action")) == route, route
        assert node.get("formmethod", form.get("method", "get")).lower() == "post"
    print("OK: IDs and three direct routes. No payload, edit, reset or keyboard testing.")


if __name__ == "__main__":
    inspect(Path(sys.argv[1]))
