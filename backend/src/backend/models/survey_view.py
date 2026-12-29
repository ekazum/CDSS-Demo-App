"""``SurveyView`` — the state of one doctor's survey, as the home screen shows it."""

from pydantic import BaseModel, ConfigDict


class SurveyView(BaseModel):
    """The doctor, the progress and the next case.

    ``rated`` and ``total`` count the survey's cases. ``next_row_id`` is the
    first case, in the survey's order, that the doctor has not rated, or
    ``None`` once every case is rated.
    """

    model_config = ConfigDict(frozen=True)

    doctor_name: str
    rated: int
    total: int
    next_row_id: int | None
