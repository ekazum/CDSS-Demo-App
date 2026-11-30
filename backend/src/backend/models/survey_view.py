"""``SurveyView`` — the state of one doctor's survey, as the home screen shows it."""

from pydantic import BaseModel, ConfigDict

from backend.models.target_view import TargetView


class SurveyView(BaseModel):
    """The doctor, the targets served, the progress and the next case.

    ``rated`` and ``total`` count the survey's cases. ``next_row_id`` is the
    first case, in the survey's order, that the doctor has not rated, or
    ``None`` once every case is rated.
    """

    model_config = ConfigDict(frozen=True)

    doctor_name: str
    targets: list[TargetView]
    rated: int
    total: int
    next_row_id: int | None
