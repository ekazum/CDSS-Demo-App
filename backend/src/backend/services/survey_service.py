"""``SurveyService`` — the survey of one doctor over the survey's cases.

Every doctor rates the same cases in the same order. A case is open to a
doctor once rated, and so is the first case not rated yet; the cases after
it open one by one. A rating is one score per question and a review, stored
on submission, so a doctor resumes on any device at the next unrated case
and returns to any rated one.
"""

import logging
from datetime import datetime, timezone

from cdss_data import CdssDataStore

from backend.errors.conflict_error import ConflictError
from backend.errors.not_found_error import NotFoundError
from backend.models.case_view import CaseView
from backend.models.rating_view import RatingView
from backend.models.survey_view import SurveyView
from backend.models.target_view import TargetView
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)


class SurveyService:
    """Answers a doctor's survey state, the survey's cases and the ratings."""

    def __init__(self, data: CdssDataStore, ratings: RatingsStore) -> None:
        """Bind the CDSS-data store and the ratings store."""
        self._data = data
        self._ratings = ratings

    def survey(self, doctor_id: int) -> SurveyView:
        """The doctor's name, the targets served, the progress and the next case.

        Raises ``NotFoundError`` for a doctor the ratings store does not hold.
        """
        name = self._ratings.doctor_name(doctor_id)
        if name is None:
            raise NotFoundError(f"no doctor {doctor_id}")
        cases = self.cases(doctor_id)
        return SurveyView(
            doctor_name=name,
            targets=[self._target()],
            rated=sum(case.rated for case in cases),
            total=len(cases),
            next_row_id=self._next_row_id(cases),
        )

    def cases(self, doctor_id: int) -> list[CaseView]:
        """The survey's cases in their order, each with ``position`` and ``rated``.

        A listed case that CDSS-data does not hold is left out, with a warning.
        """
        recorded = {int(case["row_id"]): case for case in self._data.cases()}
        listed = self._ratings.survey()
        missing = [row_id for row_id in listed if row_id not in recorded]
        if missing:
            logger.warning("SurveyService: survey cases not in CDSS-data: %s", missing)
        rated = self._ratings.rated(doctor_id)
        return [
            CaseView(row_id=row_id, position=position, age=recorded[row_id]["age"],
                     gender=recorded[row_id]["gender"], rated=row_id in rated)
            for position, row_id in enumerate(
                [row_id for row_id in listed if row_id in recorded], start=1)
        ]

    def check_open(self, doctor_id: int, row_id: int) -> None:
        """Pass for a case that is open to the doctor.

        Raises ``NotFoundError`` for a ``row_id`` outside the survey and
        ``ConflictError`` for a case that opens later.
        """
        cases = self.cases(doctor_id)
        case = next((case for case in cases if case.row_id == row_id), None)
        if case is None:
            raise NotFoundError(f"no case {row_id}")
        if not case.rated and row_id != self._next_row_id(cases):
            raise ConflictError(
                f"case {row_id} opens once the cases before it are rated")

    def rating(self, doctor_id: int, row_id: int) -> RatingView:
        """The doctor's stored rating of the case.

        Raises ``NotFoundError`` for a ``row_id`` outside the survey and for
        a case the doctor has not rated.
        """
        stored = self._ratings.rating(doctor_id, row_id)
        if stored is None or row_id not in self._ratings.survey():
            raise NotFoundError(f"doctor {doctor_id} has no rating of case {row_id}")
        return RatingView(row_id=stored.row_id, scores=stored.scores,
                          review=stored.review, submitted_at=stored.submitted_at)

    def submit(self, doctor_id: int, row_id: int, scores: dict[str, int],
               review: str | None) -> RatingView:
        """Store the rating, replacing an earlier one; return it as stored.

        Raises ``NotFoundError`` for a ``row_id`` outside the survey and
        ``ConflictError`` for a case that opens later.
        """
        self.check_open(doctor_id, row_id)
        submitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._ratings.save_rating(doctor_id, row_id, scores, review, submitted_at)
        logger.info("SurveyService: doctor %d rated case %d.", doctor_id, row_id)
        return RatingView(row_id=row_id, scores=dict(scores), review=review,
                          submitted_at=submitted_at)

    def _target(self) -> TargetView:
        """The target of the run CDSS-data was built from, by the name its journeys show."""
        target = self._data.meta()["target"]
        names = self._data.target_names()
        return TargetView(id=target, name=names[0] if names else target)

    @staticmethod
    def _next_row_id(cases: list[CaseView]) -> int | None:
        """The first case not rated yet, or ``None`` once every case is rated."""
        return next((case.row_id for case in cases if not case.rated), None)
