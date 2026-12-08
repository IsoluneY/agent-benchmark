"""参考解：describe_* 返回 TokenLabel，并同步 __str__ 与语法错误信息。"""

import sys
from pathlib import Path

LEXER_EDITS = [
    (
        "class Token(t.NamedTuple):\n",
        "class TokenLabel(t.NamedTuple):\n"
        '    """A described token: the text to show and the raw token type."""\n\n'
        "    text: str\n"
        "    kind: str\n\n\n"
        "class Token(t.NamedTuple):\n",
    ),
    (
        'def describe_token(token: "Token") -> str:\n',
        'def describe_token(token: "Token") -> "TokenLabel":\n',
    ),
    (
        "        return token.value\n",
        "        return TokenLabel(text=token.value, kind=token.type)\n",
    ),
    (
        "    return _describe_token_type(token.type)\n",
        "    return TokenLabel(text=_describe_token_type(token.type), kind=token.type)\n",
    ),
    (
        "def describe_token_expr(expr: str) -> str:\n",
        'def describe_token_expr(expr: str) -> "TokenLabel":\n',
    ),
    (
        "            return value\n",
        "            return TokenLabel(text=value, kind=type)\n",
    ),
    (
        "    return _describe_token_type(type)\n",
        "    return TokenLabel(text=_describe_token_type(type), kind=type)\n",
    ),
    (
        '        return getattr(sys.modules[__name__], "describe_" + "token")(self)\n',
        '        return getattr(sys.modules[__name__], "describe_" + "token")(self).text\n',
    ),
    (
        '                f"unexpected end of template, expected {expr!r}.",',
        '                f"unexpected end of template, expected {expr.text!r}.",',
    ),
    (
        "                f\"expected token {expr!r}, got {getattr(sys.modules[__name__], 'describe_' + 'token')(self.current)!r}\",",
        "                f\"expected token {expr.text!r}, got {getattr(sys.modules[__name__], 'describe_' + 'token')(self.current).text!r}\",",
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
    package = workspace / "inputs" / "project" / "src" / "jinja2"
    if defective:
        # 只改了两个描述函数，没有同步使用它们的地方。
        apply(package / "lexer.py", LEXER_EDITS[:7])
    else:
        apply(package / "lexer.py", LEXER_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
