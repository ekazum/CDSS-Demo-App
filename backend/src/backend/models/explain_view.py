"""``ExplainView`` — the explanation of an ended episode."""

from pydantic import BaseModel, ConfigDict


class ExplainView(BaseModel):
    """The explanation text, as the lab recorded it."""

    model_config = ConfigDict(frozen=True)

    text: str
