"""``AdminRatingsView`` — the admin's ratings screen."""

from pydantic import BaseModel, ConfigDict

from backend.models.rated_case_view import RatedCaseView


class AdminRatingsView(BaseModel):
    """The judge model, the number of doctors, and the cases with their ratings."""

    model_config = ConfigDict(frozen=True)

    judge_model: str
    doctors: int
    cases: list[RatedCaseView]
