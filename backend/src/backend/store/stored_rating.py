"""``StoredRating`` — one doctor's rating of one case, as ``ratings.db`` holds it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StoredRating:
    """The doctor, the case, the scores by question, the review and the submission time."""

    doctor_id: int
    row_id: int
    scores: dict[str, int]
    review: str | None
    submitted_at: str
