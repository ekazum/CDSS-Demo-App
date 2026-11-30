"""``SectionView`` — one section of the ED visit record known at the outset."""

from pydantic import BaseModel, ConfigDict


class SectionView(BaseModel):
    """A section by its display name; ``text`` is ``None`` when it holds no data."""

    model_config = ConfigDict(frozen=True)

    display_name: str
    text: str | None
