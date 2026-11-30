"""``RatingBody`` — the rating a doctor submits for one case."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

# The questions of the rating, in the order the form asks them.
QUESTIONS = ("decisions", "faithful", "clinical", "complete")
# Bounds of one score, inclusive.
MIN_SCORE = 1
MAX_SCORE = 10
# Characters a review may hold.
MAX_REVIEW_LENGTH = 4000


class RatingBody(BaseModel):
    """One score per question and an optional free-text review."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scores: dict[str, int]
    review: str | None = Field(default=None, max_length=MAX_REVIEW_LENGTH)

    @field_validator("scores")
    @classmethod
    def _one_score_per_question(cls, value: dict[str, int]) -> dict[str, int]:
        if set(value) != set(QUESTIONS):
            raise ValueError(
                f"scores must hold exactly the questions {list(QUESTIONS)}")
        outside = sorted(question for question, score in value.items()
                         if not MIN_SCORE <= score <= MAX_SCORE)
        if outside:
            raise ValueError(
                f"scores of {outside} are outside {MIN_SCORE} to {MAX_SCORE}")
        return value
