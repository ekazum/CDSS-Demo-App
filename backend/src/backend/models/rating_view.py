"""``RatingView`` — a doctor's stored rating of one case."""

from pydantic import BaseModel, ConfigDict


class RatingView(BaseModel):
    """The scores by question, the review, and when the rating was submitted."""

    model_config = ConfigDict(frozen=True)

    row_id: int
    scores: dict[str, int]
    review: str | None
    submitted_at: str
