"""``DoctorRatingView`` — one doctor's rating of a case, on the admin's ratings screen."""

from pydantic import BaseModel, ConfigDict


class DoctorRatingView(BaseModel):
    """The doctor, the score of each question, the review and the submission time."""

    model_config = ConfigDict(frozen=True)

    doctor_id: int
    doctor_name: str
    scores: dict[str, int]
    review: str | None
    submitted_at: str
