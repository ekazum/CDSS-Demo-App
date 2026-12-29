"""``VisitFilter`` — the visits a cdss-survey tool counts, lists or chooses from; every condition is optional."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.models.case_kind import CaseKind, ControlType


class VisitFilter(BaseModel):
    """Conditions a visit meets to match; a condition left out matches every visit."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target: Literal["y1", "y2", "y3", "any"] = Field(
        "any", description="The prediction target of the visit; describe counts the visits of each")
    kind: CaseKind | Literal["any"] = Field(
        "any", description="What the visit is: the agent's journey, the real one, or a control")
    control_type: ControlType | Literal["any"] = Field(
        "any", description="Only controls of this type: other_tests, with another patient's tests, or reversed, "
                           "with the tests in the reversed order")
    outcome: Literal["positive", "negative", "any"] = Field(
        "any", description="The true value of the visit's target: positive or negative")
    age_min: int | None = Field(None, ge=0, description="Youngest patient age, in years")
    age_max: int | None = Field(None, ge=0, description="Oldest patient age, in years")
    sex: Literal["F", "M", "any"] = "any"
    words_min: int | None = Field(None, ge=0, description="Fewest words in the presentation the doctor reads")
    words_max: int | None = Field(None, ge=0, description="Most words in the presentation the doctor reads")
    steps_min: int | None = Field(None, ge=0, description="Fewest steps in the journey the doctor sees")
    steps_max: int | None = Field(None, ge=0, description="Most steps in the journey the doctor sees")
    tests_min: int | None = Field(None, ge=0, description="Fewest tests in the journey")
    tests_max: int | None = Field(None, ge=0, description="Most tests in the journey")
    sub_policy: str | None = Field(
        None, description="A sub-policy that ordered tests in the journey, such as 'Initial analysis'; "
                          "describe lists them")
    text: list[str] = Field(
        default_factory=list,
        description="Words or phrases to look for in the chief complaint, history, triage and test results; "
                    "word endings are matched, so 'fracture' finds 'fractures'")
    text_match: Literal["any", "all"] = Field("any", description="Whether one phrase of text or all must appear")
    risk_min: float | None = Field(None, ge=0, le=1, description="Lowest final predicted risk, 0 to 1")
    risk_max: float | None = Field(None, ge=0, le=1, description="Highest final predicted risk, 0 to 1")
    prediction: Literal["right", "wrong", "any"] = Field(
        "any", description="Whether the final predicted risk, read at 50%, agrees with the outcome")
    rated: Literal["unrated", "rated", "any"] = Field(
        "any", description="Whether any doctor has rated the visit")
    in_survey: Literal["in", "out", "any"] = Field(
        "any", description="Whether the visit is in any doctor's list now")
