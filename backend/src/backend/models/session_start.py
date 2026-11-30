"""``SessionStart`` — the request that opens a session on a case."""

from pydantic import BaseModel, ConfigDict


class SessionStart(BaseModel):
    """The case the session runs on."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    row_id: int
