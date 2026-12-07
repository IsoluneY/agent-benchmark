"""Apache error log 的行分类。"""


def classify(line):
    """返回 "error"、"notice" 或 "unknown"。"""
    if "[error]" in line:
        return "error"
    if "[notice]" in line:
        return "notice"
    return "unknown"
