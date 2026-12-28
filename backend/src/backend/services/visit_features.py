"""``VisitFeatures`` — one visit in the terms the cdss-survey MCP filters and chooses by."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VisitFeatures:
    """A case of CDSS-data: its outcome, patient, presentation length, journey and final risk.

    ``label`` is 1 for an admitted visit. ``words`` counts the presentation
    the doctor reads before the journey; ``steps`` and ``tests`` are the
    journey as the doctor sees it; ``sub_policies`` the sub-policies that
    ordered its tests.
    """

    row_id: int
    label: int
    age: int
    gender: str
    words: int
    steps: int
    tests: int
    sub_policies: tuple[str, ...]
    final_risk: float
