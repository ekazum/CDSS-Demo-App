"""``MemberView`` — one test revealed by a send step."""

from pydantic import BaseModel, ConfigDict


class MemberView(BaseModel):
    """A member test by its display name; ``text`` is ``None`` when it holds no data."""

    model_config = ConfigDict(frozen=True)

    display_name: str
    text: str | None
