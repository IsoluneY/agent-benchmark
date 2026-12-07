"""日志事件的分类口径。

安全团队统一的口径：先从每行取出主机名、进程名和消息正文，再按 RULES 的顺序
用消息正文做子串匹配，命中第一条即归类；都没命中算 "other"。空白行和无法解析
的行不计入任何类别。
"""

import re

LINE = re.compile(
    r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+(\S+)\s+([^\s:\[(]+)"
    r"(?:\([^)]*\))?(?:\[\d+\])?:\s?(.*)$"
)

RULES = [
    ("auth_failure", "authentication failure"),
    ("invalid_user", "Invalid user"),
    ("login_ok", "Accepted password"),
    ("session_open", "session opened"),
    ("session_close", "session closed"),
    ("sudo_command", "sudo:"),
    ("connection_close", "Connection closed"),
]


def parse(line):
    """返回 (host, process, message)；无法解析时返回 None。"""
    match = LINE.match(line.rstrip("\n"))
    if not match:
        return None
    return match.group(1), match.group(2), match.group(3)


def classify(message):
    """按 RULES 顺序匹配消息正文，返回类别名。"""
    for name, needle in RULES:
        if needle in message:
            return name
    return "other"
