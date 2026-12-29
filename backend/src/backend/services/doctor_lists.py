"""``DoctorLists`` — the visits of each doctor, and which visits a doctor may still be given.

Each doctor has a list of cases in an order of its own. An ED visit belongs
to one doctor: the one whose list holds a case of it, or who rated one. So
two doctors never read the same patient, and no doctor reads a patient
twice, under two targets. The admin and the cdss-survey MCP both write the
lists through this class, one change at a time.
"""

import logging
import threading

from cdss_data import CdssDataStore

from backend.errors.conflict_error import ConflictError
from backend.errors.not_found_error import NotFoundError
from backend.services.visit_numbers import VisitNumbers
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)


class DoctorLists:
    """Reads and changes the doctors' lists, and keeps each visit with one doctor."""

    def __init__(self, data: CdssDataStore, ratings: RatingsStore) -> None:
        """Bind the CDSS-data store and the ratings store."""
        self._data = data
        self._ratings = ratings
        self._changing = threading.Lock()

    def of(self, doctor_id: int) -> list[int]:
        """The doctor's cases that CDSS-data holds, in the doctor's order."""
        recorded = {int(case["row_id"]) for case in self._data.cases()}
        return [row_id for row_id in self._ratings.doctor_list(doctor_id) if row_id in recorded]

    def all(self) -> dict[int, list[int]]:
        """The list of every doctor, an empty one included, by ``doctor_id``."""
        recorded = {int(case["row_id"]) for case in self._data.cases()}
        lists = self._ratings.lists()
        return {doctor.doctor_id: [row_id for row_id in lists.get(doctor.doctor_id, []) if row_id in recorded]
                for doctor in self._ratings.doctors()}

    def free(self, doctor_id: int) -> set[int]:
        """The cases the doctor's list may hold: those in it, and those of visits no other doctor has.

        A visit the doctor rated under another target is left out too.
        """
        cases = self._data.cases()
        visits = VisitNumbers(cases)
        own = set(self._ratings.doctor_list(doctor_id))
        listed = {visits.of(row_id) for doctor, row_ids in self._ratings.lists().items()
                  if doctor != doctor_id for row_id in row_ids}
        ratings = self._ratings.ratings()
        own_rated = {rating.row_id for rating in ratings if rating.doctor_id == doctor_id}
        rated = {visits.of(rating.row_id) for rating in ratings}
        return {row_id for row_id in (int(case["row_id"]) for case in cases)
                if row_id in own
                or (visits.of(row_id) not in listed
                    and (row_id in own_rated or visits.of(row_id) not in rated))}

    def save(self, doctor_id: int, row_ids: list[int], undoable: bool = False) -> None:
        """Make these cases the doctor's list, in this order; ``undoable`` keeps the earlier list for one undo.

        Raises ``NotFoundError`` for an unknown doctor or case, and
        ``ConflictError`` for a visit listed twice or that another doctor
        has; nothing changes then.
        """
        with self._changing:
            self._check(doctor_id, row_ids)
            self._ratings.save_list(doctor_id, row_ids, undoable)

    def undo(self, doctor_id: int) -> None:
        """Put back the doctor's list as it was before the last undoable change, once.

        Raises ``ConflictError`` when none is kept, and when another doctor
        has since been given one of its visits; nothing changes then.
        """
        with self._changing:
            kept = self._ratings.kept_list(doctor_id)
            if kept is None:
                raise ConflictError("there is no earlier list of this doctor to put back")
            recorded = {int(case["row_id"]) for case in self._data.cases()}
            self._check(doctor_id, [row_id for row_id in kept if row_id in recorded])
            self._ratings.restore_list(doctor_id)

    def delete_doctor(self, doctor_id: int) -> None:
        """Remove a doctor who has rated nothing; the visits of the list are free again.

        Raises ``NotFoundError`` for an unknown doctor, and
        ``ConflictError`` for one with a rating; nothing changes then.
        """
        with self._changing:
            if self._ratings.doctor_name(doctor_id) is None:
                raise NotFoundError(f"no doctor {doctor_id}")
            if not self._ratings.delete_doctor(doctor_id):
                raise ConflictError(f"doctor {doctor_id} has ratings; nothing was deleted")

    def _check(self, doctor_id: int, row_ids: list[int]) -> None:
        """Raise when the doctor may not have exactly these cases, naming the ones in the way."""
        if self._ratings.doctor_name(doctor_id) is None:
            raise NotFoundError(f"no doctor {doctor_id}")
        cases = self._data.cases()
        recorded = {int(case["row_id"]) for case in cases}
        unknown = [row_id for row_id in row_ids if row_id not in recorded]
        if unknown:
            raise NotFoundError(f"no such visits: {unknown}; nothing was changed")
        visits = VisitNumbers(cases)
        numbers = [visits.of(row_id) for row_id in row_ids]
        twice = [row_id for row_id, number in zip(row_ids, numbers) if numbers.count(number) > 1]
        if twice:
            raise ConflictError(f"the same patient visit is listed twice: {twice}; nothing was changed")
        free = self.free(doctor_id)
        held = [row_id for row_id in row_ids if row_id not in free]
        if held:
            raise ConflictError(f"another doctor has these visits, or this doctor rated them under "
                                f"another target: {held}; nothing was changed")
