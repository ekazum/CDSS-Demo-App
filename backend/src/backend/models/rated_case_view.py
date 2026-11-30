"""``RatedCaseView`` — one case with the judge's scores and the doctors' ratings."""

from pydantic import BaseModel, ConfigDict

from backend.models.doctor_rating_view import DoctorRatingView


class RatedCaseView(BaseModel):
    """A case, the judge's score of its explanation on each axis, and each doctor's rating.

    ``position`` is ``None`` outside the survey. ``judge`` holds one score per
    axis the judge scored, and is empty for a case the judge did not score.
    """

    model_config = ConfigDict(frozen=True)

    row_id: int
    position: int | None
    age: int
    gender: str
    chief_complaint: str | None
    label: int
    judge: dict[str, float | None]
    ratings: list[DoctorRatingView]
