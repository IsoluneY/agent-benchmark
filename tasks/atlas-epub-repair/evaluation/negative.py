import sys
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from reference import X, solve, xml


def near_miss(workspace):
    solve(workspace)
    path = workspace / "out/coast.epub"
    with ZipFile(path) as archive:
        files = [(entry, archive.read(entry)) for entry in archive.infolist()]
    with ZipFile(path, "w") as archive:
        for entry, data in files:
            if entry.filename == "Book/Text/coast.xhtml":
                root = ET.fromstring(data)
                note = root.find(f".//{X}aside[@id='fn-1']")
                note.remove(note[-1])
                data = xml(root)
            archive.writestr(entry, data)


if __name__ == "__main__":
    near_miss(Path(sys.argv[1]))
