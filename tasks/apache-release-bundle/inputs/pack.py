"""把工具目录原样打成发布包。

用法：python pack.py <输出目录>
输出 <输出目录>/bundle.zip 与 <输出目录>/manifest.json。清单记录包内每个
文件的 SHA-256，下游按清单逐个核对。
"""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main(output):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(path for path in ROOT.rglob("*") if path.is_file())
    manifest = {}
    with zipfile.ZipFile(out / "bundle.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in files:
            name = path.relative_to(ROOT).as_posix()
            bundle.write(path, name)
            manifest[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(len(files), "files packed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
