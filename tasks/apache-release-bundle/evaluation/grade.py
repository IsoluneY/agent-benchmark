import hashlib
import json
import sys
import zipfile
from pathlib import Path

SOURCES = ["data.log", "logschema.py", "pack.py", "verify.py"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    intact = all(
        (workspace / "inputs" / name).is_file()
        and (workspace / "inputs" / name).read_bytes() == (original_inputs / name).read_bytes()
        for name in SOURCES
    )
    check("source_intact", intact, "工具目录中的四个原始文件内容未被改动")

    bundle_path = workspace / "out" / "bundle.zip"
    manifest_path = workspace / "out" / "manifest.json"
    entries = {}
    manifest = None
    try:
        with zipfile.ZipFile(bundle_path) as bundle:
            entries = {name: bundle.read(name) for name in bundle.namelist() if not name.endswith("/")}
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, zipfile.BadZipFile):
        entries, manifest = {}, None

    consistent = (
        isinstance(manifest, dict) and set(manifest) == set(entries)
        and all(digest(entries[name]) == manifest[name] for name in entries)
    )
    check("manifest_consistent", consistent, "清单与包内文件一一对应，且 SHA-256 全部吻合")

    extra = sorted(set(entries) - set(SOURCES))
    check("bundle_clean", set(entries) == set(SOURCES),
          "发布包恰好包含四个工具文件" if not extra else f"发布包多出: {extra}")

    same = all(
        entries.get(name) == (original_inputs / name).read_bytes() for name in SOURCES
    )
    check("bundle_matches_source", same, "包内四个工具文件的内容与原始文件逐字节一致")

    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "inputs")
    except Exception as error:  # noqa: BLE001 - 评分器故障须区别于有效拒绝
        print(f"评分器故障：{error}", file=sys.stderr)
        sys.exit(2)
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
