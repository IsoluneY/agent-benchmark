"""Read project names from parsed requirements.

The parsed project name is exposed as ``project_name`` on ``Requirement``.
"""

from ...requirements import Requirement


def project_of(text: str) -> str:
    return Requirement(text).project_name
