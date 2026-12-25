"""Direct clicks all work, but the retired button blocks the reservation default."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from reference import solve


def near_miss(workspace):
    solve(workspace)
    path = workspace / "out/booking.xhtml"
    page = ET.parse(path)
    page.find(".//*[@id='old']").set("type", "submit")
    page.write(path, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    near_miss(Path(sys.argv[1]))
