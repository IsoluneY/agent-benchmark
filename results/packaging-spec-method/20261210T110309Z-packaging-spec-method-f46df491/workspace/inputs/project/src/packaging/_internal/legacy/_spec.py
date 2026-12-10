"""Check versions against compatibility ranges.

Older release notes stored the range as a string and asked the parsed set
whether it contains the version.
"""

from ...specifiers import SpecifierSet


def allows(range_text: str, version: str) -> bool:
    return SpecifierSet(range_text).matches(version)
