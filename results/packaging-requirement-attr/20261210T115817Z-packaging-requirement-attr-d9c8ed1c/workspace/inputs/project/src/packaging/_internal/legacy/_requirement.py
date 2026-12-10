"""Read project names from parsed requirements.

Older report code stored the parsed name on the ``name`` attribute; the reader
keeps that lookup in one place and uses the renamed ``project_name`` attribute.
"""

from ...requirements import Requirement


def project_of(text: str) -> str:
    return Requirement(text).project_name
