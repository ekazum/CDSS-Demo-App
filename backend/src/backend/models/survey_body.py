"""``SurveyBody`` — the survey the admin saves."""

from pydantic import BaseModel, ConfigDict, field_validator


class SurveyBody(BaseModel):
    """The cases of the survey, in the order every doctor follows."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    row_ids: list[int]

    @field_validator("row_ids")
    @classmethod
    def _each_case_once(cls, value: list[int]) -> list[int]:
        repeated = sorted({row_id for row_id in value if value.count(row_id) > 1})
        if repeated:
            raise ValueError(f"cases listed twice: {repeated}")
        return value
