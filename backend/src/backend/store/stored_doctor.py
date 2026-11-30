"""``StoredDoctor`` — one doctor, as ``ratings.db`` holds it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StoredDoctor:
    """The name of a doctor, the creation time, and the time the link was revoked.

    ``revoked_at`` is ``None`` while the link is valid.
    """

    doctor_id: int
    name: str
    created_at: str
    revoked_at: str | None
