"""``DoctorsView`` — the admin's doctors screen."""

from pydantic import BaseModel, ConfigDict

from backend.models.doctor_view import DoctorView


class DoctorsView(BaseModel):
    """The doctors, and the number of cases in all their lists."""

    model_config = ConfigDict(frozen=True)

    total: int
    doctors: list[DoctorView]
