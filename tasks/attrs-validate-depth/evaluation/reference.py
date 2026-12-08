"""参考解：validate 增加必填 deep 参数，并同步旧记录重验。"""

import sys
from pathlib import Path


def patch_make(path):
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    out = []
    in_validate = False
    patched = 0
    for line in lines:
        if line == "def validate(inst):":
            out.append("def validate(inst, *, deep: bool):")
            in_validate = True
            continue
        if in_validate and line == "    for a in fields(inst.__class__):":
            out.append(line)
            out.append("        value = getattr(inst, a.name)")
            continue
        if in_validate and line == "            v(inst, a, getattr(inst, a.name))":
            out.append("            v(inst, a, value)")
            out.append(
                '        if deep and getattr(type(value), "__attrs_attrs__", None) is not None:'
            )
            out.append("            validate(value, deep=True)")
            patched += 1
            in_validate = False
            continue
        out.append(line)
    if patched != 1:
        raise ValueError(f"validate 的循环未找到或重复: {patched}")
    path.write_text("\n".join(out), encoding="utf-8", newline="\n")


def patch_old(path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    old = "        check(record)\n"
    if old not in text:
        raise ValueError("旧记录重验的调用未找到")
    path.write_text(text.replace(old, "        check(record, deep=False)\n", 1),
                    encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "attr"
    patch_make(package / "_make.py")
    if not defective:
        patch_old(package / "_old_schema.py")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
