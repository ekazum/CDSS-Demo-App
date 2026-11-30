"""``HealthView`` — the answer of the health route."""

from pydantic import BaseModel, ConfigDict


class HealthView(BaseModel):
    """Whether the application is serving."""

    model_config = ConfigDict(frozen=True)

    status: str
