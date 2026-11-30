"""``StepView`` — one decision of a recorded journey.

The fields carry the meaning of the CDSS step dict.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.models.member_view import MemberView


class StepView(BaseModel):
    """What the agent did at one step, what it returned, and the risk around it."""

    model_config = ConfigDict(frozen=True)

    index: int
    kind: Literal["acquire", "pick", "send", "consult", "stop"]
    display_name: str
    text: str | None
    members: list[MemberView] | None
    group: str | None
    picked: int | None
    group_size: int | None
    cost: float
    duration: float
    probs_before: list[float]
    probs_after: list[float]
