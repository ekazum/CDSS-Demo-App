"""``CaseKind`` — what a case of the survey is: the agent's journey, the real one, or a control.

A control is one of two: the journey with its tests in the reversed order, or
with another patient's tests.
"""

from typing import Any, Literal

CaseKind = Literal["agent", "real", "control"]
ControlType = Literal["other_tests", "reversed"]
# What a choice may ask a number of: a kind, or one type of control.
KindChoice = CaseKind | ControlType

# Kind of a case whose row in CDSS-data names none.
DEFAULT_KIND = "agent"
CONTROL_KIND = "control"


def case_kind(case: dict[str, Any]) -> str:
    """The kind of a case row. Any: a case row holds mixed column values."""
    return str(case.get("kind") or DEFAULT_KIND)


def control_type(case: dict[str, Any]) -> str | None:
    """Which control a case row is; ``None`` for another kind, and in a file that does not say. Any: as above."""
    name = case.get("control_type")
    return str(name) if name and case_kind(case) == CONTROL_KIND else None
