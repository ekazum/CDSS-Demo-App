"""``Candidate`` — one test-split ED visit with a true label of a run's target."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    """What the case row of a visit records beside its journey."""

    row_id: int
    label: int
    age: int
    gender: str
    panels_recorded: int
