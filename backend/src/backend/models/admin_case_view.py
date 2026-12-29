"""``AdminCaseView`` — one case of CDSS-data, as the admin's survey table lists it."""

from pydantic import BaseModel, ConfigDict


class AdminCaseView(BaseModel):
    """A case: what the admin chooses by, its place in the picked doctor's list and its ratings.

    ``target`` is the short name of the case's target, such as "y1", or
    "unknown", and ``kind`` what the case is: "agent", "real" or "control".
    ``control_type`` is "other_tests" or "reversed" for a control, and ``None``
    for another kind or where the file does not say.
    Cases with the same ``visit`` are one ED visit. ``position`` is ``None``
    outside the picked doctor's list, and ``offered`` tells whether that list
    may hold the case. ``doctor_name`` is the doctor whose list holds it.
    ``rated_by`` counts the doctors who rated the case. ``label`` is the outcome, which only the
    admin routes carry. ``words`` counts the words of the presentation the
    doctor reads before the journey.
    """

    model_config = ConfigDict(frozen=True)

    row_id: int
    target: str
    kind: str
    control_type: str | None
    visit: int
    age: int
    gender: str
    chief_complaint: str | None
    panels_recorded: int
    step_count: int
    words: int
    label: int
    position: int | None
    offered: bool
    doctor_name: str | None
    rated_by: int
