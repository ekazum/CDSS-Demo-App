"""``StepTestView`` — one test of a journey step."""

from pydantic import BaseModel, ConfigDict


class StepTestView(BaseModel):
    """A test by its display name; ``text`` is ``None`` when it holds no data."""

    model_config = ConfigDict(frozen=True)

    display_name: str
    text: str | None
