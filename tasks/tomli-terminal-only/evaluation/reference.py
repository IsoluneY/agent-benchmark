import sys
from pathlib import Path


SIGNATURES = [
    (
        "def load(__fp: IO[bytes], *, parse_float: ParseFloat = float) -> dict[str, Any]:",
        "def load(\n"
        "    __fp: IO[bytes], *, parse_float: ParseFloat = float, strict: bool = True\n"
        ") -> dict[str, Any]:",
    ),
    (
        "def loads(__s: str, *, parse_float: ParseFloat = float) -> dict[str, Any]:",
        "def loads(\n"
        "    __s: str, *, parse_float: ParseFloat = float, strict: bool = True\n"
        ") -> dict[str, Any]:",
    ),
]

PLUMBING = [
    (
        "    return loads(s, parse_float=parse_float)",
        "    return loads(s, parse_float=parse_float, strict=strict)",
    ),
    (
        "            pos = key_value_rule(src, pos, out, header, parse_float)",
        "            pos = key_value_rule(src, pos, out, header, parse_float, strict)",
    ),
    (
        "def key_value_rule(\n"
        "    src: str, pos: Pos, out: Output, header: Key, parse_float: ParseFloat\n"
        ") -> Pos:",
        "def key_value_rule(\n"
        "    src: str,\n"
        "    pos: Pos,\n"
        "    out: Output,\n"
        "    header: Key,\n"
        "    parse_float: ParseFloat,\n"
        "    strict: bool,\n"
        ") -> Pos:",
    ),
    (
        "    if key_stem in nest:\n"
        '        raise TOMLDecodeError("Cannot overwrite a value", src, pos)',
        "    if key_stem in nest and strict:\n"
        '        raise TOMLDecodeError("Cannot overwrite a value", src, pos)',
    ),
]


def apply(project, pairs):
    parser = project / "src" / "tomli" / "_parser.py"
    text = parser.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise ValueError(f"未找到待替换片段：{old.splitlines()[0][:60]!r}")
        text = text.replace(old, new, 1)
    parser.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    project = workspace / "inputs" / "project"
    if defective:
        # 只加了参数签名，没有把 strict 传下去 —— 半成品。
        apply(project, SIGNATURES)
    else:
        apply(project, SIGNATURES + PLUMBING)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
