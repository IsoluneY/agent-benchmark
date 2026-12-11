"""Read project names from parsed requirements.

Older report code expected the parsed project name on a ``name`` attribute;
the reader maps that lookup to :attr:`Requirement.project_name` in one place.
"""

from ...requirements import Requirement


def project_of(text: str) -> str:
    return Requirement(text).project_name
