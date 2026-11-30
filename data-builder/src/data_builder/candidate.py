"""``Candidate`` — one test-split ED visit offered for selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    """What the selection ranks a visit by, and what its case row records."""

    row_id: int
    label: int
    age: int
    gender: str
    panels_recorded: int
