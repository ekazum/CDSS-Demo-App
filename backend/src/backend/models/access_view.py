"""``AccessView`` — the access tokens of the server, as the Access screen shows them."""

from pydantic import BaseModel, ConfigDict


class AccessView(BaseModel):
    """When the valid upload token and the valid Claude token were made; ``None`` while there is none."""

    model_config = ConfigDict(frozen=True)

    upload_created_at: str | None
    claude_created_at: str | None
