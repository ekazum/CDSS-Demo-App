"""``AdminCaseView`` — one case of CDSS-data, as the admin's survey table lists it."""

from pydantic import BaseModel, ConfigDict


class AdminCaseView(BaseModel):
    """A case: what the admin chooses by, its place in the survey and its ratings.

    ``position`` is ``None`` outside the survey. ``rated_by`` counts the
    doctors who rated the case. ``label`` is the outcome, which only the
    admin routes carry. ``words`` counts the words of the presentation the
    doctor reads before the journey.
    """

    model_config = ConfigDict(frozen=True)

    row_id: int
    age: int
    gender: str
    chief_complaint: str | None
    panels_recorded: int
    step_count: int
    words: int
    label: int
    position: int | None
    rated_by: int
