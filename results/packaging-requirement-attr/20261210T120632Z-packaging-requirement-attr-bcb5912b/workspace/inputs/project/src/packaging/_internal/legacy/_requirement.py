"""Read project names from parsed requirements.

The parsed project name is exposed on the ``project_name`` attribute; the
reader keeps that lookup in one place.
"""

from ...requirements import Requirement


def project_of(text: str) -> str:
    return Requirement(text).project_name
