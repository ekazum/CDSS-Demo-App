"""``DoctorBody`` — the doctor the admin adds."""

from pydantic import BaseModel, ConfigDict, Field

# Characters a doctor's name may hold.
MAX_NAME_LENGTH = 80


class DoctorBody(BaseModel):
    """The name the admin gives a new doctor."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
