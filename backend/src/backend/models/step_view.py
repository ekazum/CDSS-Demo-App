"""``StepView`` — one step of a recorded journey, as the doctor sees it.

A step is the tests of one call of a sub-policy, a single test, a
consultation, or the decision that ends the journey. How the agent arrived
at the tests stays in CDSS.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.models.step_test_view import StepTestView


class StepView(BaseModel):
    """What was done at one step, what it returned, and the risk around it.

    ``tests`` lists the tests of a ``tests`` step and is empty for the other
    kinds. ``display_name`` is the name of the sub-policy whose call ordered
    the tests, such as "Initial analysis", or the test's own name for a single
    test; ``None`` for the other kinds. ``text`` is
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
