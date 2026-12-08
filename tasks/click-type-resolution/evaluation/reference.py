"""参考解：convert_type 返回 ResolvedType，describe 提供描述，并同步四处调用。"""

import sys
from pathlib import Path

TYPES_EDITS = [
    ("import typing as t\n", "import typing as t\nfrom dataclasses import dataclass\n"),
    (
        "def convert_type(ty: t.Optional[t.Any], default: t.Optional[t.Any] = None) -> ParamType:\n",
        "@dataclass(frozen=True)\n"
        "class ResolvedType:\n"
        '    """A resolved parameter type plus where the resolution came from."""\n\n'
        "    param_type: ParamType\n"
        "    origin: str\n\n\n"
        "def _origin(ty: t.Optional[t.Any], default: t.Optional[t.Any]) -> str:\n"
        "    if isinstance(ty, ParamType):\n"
        '        return "param_type"\n'
        "    if isinstance(ty, tuple):\n"
        '        return "tuple"\n'
        "    if ty is None:\n"
        '        return "inferred" if default is not None else "default"\n'
        "    if ty is str or ty is int or ty is float or ty is bool:\n"
        "        return ty.__name__\n"
        '    return "callable"\n\n\n'
        "def convert_type(\n"
        "    ty: t.Optional[t.Any], default: t.Optional[t.Any] = None\n"
        ") -> ResolvedType:\n"
        '    """Find the most appropriate :class:`ParamType` and report where it came from."""\n'
        "    return ResolvedType(\n"
        "        param_type=_convert_type(ty, default), origin=_origin(ty, default)\n"
        "    )\n\n\n"
        "def describe(ty: t.Optional[t.Any], default: t.Optional[t.Any] = None) -> str:\n"
        '    """Return a short human-readable description of the resolved type."""\n'
        "    resolved = convert_type(ty, default)\n"
        '    return f"{resolved.param_type.name.upper()}: {resolved.origin}"\n\n\n'
        "def _convert_type(\n"
        "    ty: t.Optional[t.Any], default: t.Optional[t.Any] = None\n"
        ") -> ParamType:\n",
    ),
    (
        "        self.types: t.Sequence[ParamType] = [_resolve(ty) for ty in types]\n",
        "        self.types: t.Sequence[ParamType] = [_resolve(ty).param_type for ty in types]\n",
    ),
]

CORE_EDITS = [
    (
        "        self.type: types.ParamType = getattr(types, \"convert_\" + \"type\")(type, default)\n",
        "        self.type: types.ParamType = getattr(types, \"convert_\" + \"type\")(type, default).param_type\n",
    ),
    (
        "            self.type = getattr(types, \"convert_\" + \"type\")(None, flag_value)\n",
        "            self.type = getattr(types, \"convert_\" + \"type\")(None, flag_value).param_type\n",
    ),
]

TERMUI_EDITS = [
    (
        "        value_proc = getattr(types_module, \"convert_\" + \"type\")(type, default)\n",
        "        value_proc = getattr(types_module, \"convert_\" + \"type\")(type, default).param_type\n",
    ),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if old not in text:
            raise ValueError(f"未找到待替换片段: {old[:60]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "click"
    apply(package / "types.py", TYPES_EDITS)
    apply(package / "core.py", CORE_EDITS)
    if not defective:
        # prompt 里也把 convert_type 的结果当可调用对象用，需要取 param_type。
        apply(package / "termui.py", TERMUI_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
