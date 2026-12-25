"""The alternative has optimal peak cost but higher total keyboard cost."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from reference import solve


def near_miss(workspace):
    solve(workspace)
    path = workspace / "out/booking.xhtml"
    page = ET.parse(path)
    keys = iter("pgrltabmnuc")
    for node in page.iter():
        if node.get("accesskey") and node.get("id") not in {"send", "save"}:
            node.set("accesskey", next(keys))
    page.write(path, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    near_miss(Path(sys.argv[1]))
