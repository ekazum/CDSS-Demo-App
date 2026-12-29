"""``CaseKind`` — what a case of the survey is: the agent's journey, the real one, or a control."""

from typing import Any, Literal

CaseKind = Literal["agent", "real", "control"]

# Kind of a case whose row in CDSS-data names none.
DEFAULT_KIND = "agent"


def case_kind(case: dict[str, Any]) -> str:
    """The kind of a case row. Any: a case row holds mixed column values."""
    return str(case.get("kind") or DEFAULT_KIND)
