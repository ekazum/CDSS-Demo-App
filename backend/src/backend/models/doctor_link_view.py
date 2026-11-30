"""``DoctorLinkView`` — a doctor with a personal link just made."""

from pydantic import BaseModel, ConfigDict


class DoctorLinkView(BaseModel):
    """The doctor and the token of the new link.

    The only response that carries a token; the server keeps its hash alone.
    """

    model_config = ConfigDict(frozen=True)

    doctor_id: int
    name: str
    token: str
