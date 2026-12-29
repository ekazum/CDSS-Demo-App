"""``AdminSurveyView`` — the admin's survey screen."""

from pydantic import BaseModel, ConfigDict

from backend.models.admin_case_view import AdminCaseView
from backend.models.run_view import RunView
from backend.models.survey_doctor_view import SurveyDoctorView


class AdminSurveyView(BaseModel):
    """The run on the server, the doctors, and every case of CDSS-data as the picked doctor's list sees it.

    ``doctor_id`` is the picked doctor, ``None`` while there is no doctor.
    """

    model_config = ConfigDict(frozen=True)

    run: RunView
    doctors: list[SurveyDoctorView]
    doctor_id: int | None
    cases: list[AdminCaseView]
