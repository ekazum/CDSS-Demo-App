"""``StepView`` — one step of a recorded journey, as the doctor sees it.

A step is one or more tests done together, a consultation, or the decision
that ends the journey. How the agent arrived at the tests stays in CDSS.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.models.step_test_view import StepTestView


class StepView(BaseModel):
    """What was done at one step, what it returned, and the risk around it.

    ``tests`` lists the tests of a ``tests`` step and is empty for the other
    kinds. ``display_name`` is the name of that step's group of tests, such
    as "Initial analysis", and ``None`` when the step has none. ``text`` is
    the answer of a consultation and ``None`` otherwise.
    """

    model_config = ConfigDict(frozen=True)

    index: int
    kind: Literal["tests", "consult", "stop"]
    display_name: str | None
    tests: list[StepTestView]
    text: str | None
    cost: float
    duration: float
    probs_before: list[float]
    probs_after: list[float]
