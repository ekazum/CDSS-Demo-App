"""``AdminSurveyView`` — the admin's survey screen."""

from pydantic import BaseModel, ConfigDict

from backend.models.admin_case_view import AdminCaseView
from backend.models.run_view import RunView


class AdminSurveyView(BaseModel):
    """The run on the server, the number of doctors, and every case of CDSS-data."""

    model_config = ConfigDict(frozen=True)

    run: RunView
    doctors: int
    cases: list[AdminCaseView]
