"""``SurveyDoctorView`` — one doctor, as the picker of the admin's survey screen lists them."""

from pydantic import BaseModel, ConfigDict


class SurveyDoctorView(BaseModel):
    """A doctor and the number of visits in the doctor's list."""

    model_config = ConfigDict(frozen=True)

    doctor_id: int
    name: str
    visits: int
