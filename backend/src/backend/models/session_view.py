"""``SessionView`` — a recorded journey with some of its steps revealed.

The fields carry the meaning of the CDSS session view. ``session_id`` names
the case and the number of steps revealed, so it advances with each step.
"""

from pydantic import BaseModel, ConfigDict

from backend.models.section_view import SectionView
from backend.models.step_view import StepView


class SessionView(BaseModel):
    """The presentation, the revealed steps and the risk after the latest one."""

    model_config = ConfigDict(frozen=True)

    session_id: str
    row_id: int
    visible: list[SectionView]
    steps: list[StepView]
    baseline_probs: list[float]
    probs: list[float]
    cost_spent: float
    duration_spent: float
    alive: bool
    termination_cause: str | None
    target_names: list[str]
