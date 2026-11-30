"""``CaseView`` — one case of the survey."""

from pydantic import BaseModel, ConfigDict


class CaseView(BaseModel):
    """A case, its place in the survey's order, and whether the doctor rated it."""

    model_config = ConfigDict(frozen=True)

    row_id: int
    position: int
    age: int
    gender: str
    rated: bool
