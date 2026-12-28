"""``AccessTokenView`` — an access token just made."""

from pydantic import BaseModel, ConfigDict

from backend.auth.access_kind import AccessKind


class AccessTokenView(BaseModel):
    """The kind of the new token, the token, and when it was made.

    Returned this once; the server keeps the token's hash alone.
    """

    model_config = ConfigDict(frozen=True)

    kind: AccessKind
    token: str
    created_at: str
