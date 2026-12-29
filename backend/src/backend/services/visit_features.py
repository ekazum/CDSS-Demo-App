"""``VisitFeatures`` — one visit in the terms the cdss-survey MCP filters and chooses by."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VisitFeatures:
    """A case of CDSS-data: its target and outcome, patient, presentation length, journey and final risk.

    ``target`` is the short name of the prediction target, such as "y1", and
    ``label`` its true value, 1 for positive; ``kind`` is "agent", "real" or
    "control", and ``control_type`` which control. Cases with the
    same ``visit`` are one ED visit. ``words`` counts the presentation the
    doctor reads before the journey; ``steps`` and ``tests`` are the
    journey as the doctor sees it; ``sub_policies`` the sub-policies that
    ordered its tests.
    """

    row_id: int
    visit: int
    target: str
    kind: str
    control_type: str | None
    label: int
    age: int
    gender: str
    chief_complaint: str | None
    words: int
    steps: int
    tests: int
    sub_policies: tuple[str, ...]
    final_risk: float
