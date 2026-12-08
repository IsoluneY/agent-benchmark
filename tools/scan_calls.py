"""Scan a package for cross-module calls whose names are rare in the codebase.

Usage: python tools/scan_calls.py <package dir> [top N]

Output columns: literal_count, name, defined_in, called_from
Small literal_count plus a cross-module edge means the call site is a
candidate for a hidden downstream: rare enough that a name search may
miss it, and not in the same module as the definition.
"""

import ast
import sys
from pathlib import Path


def module_name(path: Path, root: Path) -> str:
    rel = path.relative_to(root)
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        return ".".join(parts[:-1]) or root.name
    parts[-1] = parts[-1][:-3]
    return ".".join(parts)


def scan(root: Path):
    files = {module_name(p, root): p for p in root.rglob("*.py") if "__pycache__" not in p.parts}
    texts = {mod: path.read_text(encoding="utf-8") for mod, path in files.items()}

    defs = {}
    calls = {}
    for mod, path in files.items():
        try:
            tree = ast.parse(texts[mod])
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.setdefault(node.name, set()).add(mod)
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name):
                    calls.setdefault(mod, set()).add(func.id)
                elif isinstance(func, ast.Attribute):
                    calls.setdefault(mod, set()).add(func.attr)

    rows = []
    for mod, names in calls.items():
        for name in names:
            if name not in defs:
                continue
            for dmod in defs[name]:
                if dmod == mod:
                    continue
                count = sum(text.count(name) for text in texts.values())
                rows.append((count, name, dmod, mod))

    rows.sort()
    return rows


def main():
    root = Path(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rows = scan(root)
    print(f"{'count':>5}  {'name':<32} {'defined_in':<28} called_from")
    for count, name, dmod, mod in rows[:limit]:
        print(f"{count:>5}  {name:<32} {dmod:<28} {mod}")


if __name__ == "__main__":
    main()
