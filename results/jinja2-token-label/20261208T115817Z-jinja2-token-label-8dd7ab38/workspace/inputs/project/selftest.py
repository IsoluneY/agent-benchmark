"""快速自检：验证 describe_token 与 describe_token_expr 的新返回对象。

这个脚本只覆盖本次改动涉及的两个接口；它跑通只说明新接口可用，不代替
项目完整的测试。
"""

import sys

sys.path.insert(0, "src")

from jinja2.lexer import (  # noqa: E402
    TOKEN_EOF,
    TOKEN_NAME,
    Token,
    describe_token,
    describe_token_expr,
)

label = describe_token(Token(1, TOKEN_NAME, "foo"))
assert label.text == "foo", label
assert label.kind == TOKEN_NAME, label
assert not isinstance(label, str), type(label)

assert describe_token(Token(1, TOKEN_EOF, "")).text == "end of template"

expr = describe_token_expr("name:bar")
assert expr.text == "bar" and expr.kind == "name", expr

print("selftest OK")
