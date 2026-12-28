"""``UploadView`` — the answer of an upload: the run it brought, and whether it serves now."""

from pydantic import BaseModel, ConfigDict


class UploadView(BaseModel):
    """The run of the uploaded file, its size, and whether it became the active run.

    ``visits`` counts its cases and ``positive`` those whose label is 1.
    ``reason`` says why a stored run did not become active; it is ``None``
    when it did. The answer names no case.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    run_label: str
    visits: int
    positive: int
    size_bytes: int
    active: bool
    reason: str | None
