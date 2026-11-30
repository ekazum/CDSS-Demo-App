"""``TargetView`` — one prediction target the survey serves."""

from pydantic import BaseModel, ConfigDict


class TargetView(BaseModel):
    """A target by its label column and its display name."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
