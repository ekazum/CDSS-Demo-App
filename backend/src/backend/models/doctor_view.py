"""``DoctorView`` — one doctor, as the admin's doctors table lists it."""

from pydantic import BaseModel, ConfigDict


class DoctorView(BaseModel):
    """A doctor: the progress through the survey and the state of the personal link.

    ``rated`` counts the survey's cases the doctor has rated. ``last_rating_at``
    is ``None`` before the first rating.
    """

    model_config = ConfigDict(frozen=True)

    doctor_id: int
    name: str
    rated: int
    last_rating_at: str | None
    link_valid: bool
