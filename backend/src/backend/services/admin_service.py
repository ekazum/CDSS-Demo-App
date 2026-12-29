"""``AdminService`` — the admin functions: doctors and links, the survey, the export, the access tokens.

The admin adds doctors and hands each a personal link, replaces or ends a
link, chooses the survey's cases among the cases of CDSS-data, downloads
the ratings, and makes the upload token. A link token and an access token
are made here, returned once, and stored as their SHA-256 hash alone.
"""

import csv
import io
import logging
from collections import Counter
from typing import Any

from cdss_data import CdssDataStore

from backend.auth.access_kind import AccessKind
from backend.auth.link_token import LinkToken
from backend.errors.not_found_error import NotFoundError
from backend.models.access_token_view import AccessTokenView
from backend.models.access_view import AccessView
from backend.models.admin_case_view import AdminCaseView
from backend.models.admin_ratings_view import AdminRatingsView
from backend.models.admin_survey_view import AdminSurveyView
from backend.models.doctor_link_view import DoctorLinkView
from backend.models.doctor_rating_view import DoctorRatingView
from backend.models.doctor_view import DoctorView
from backend.models.doctors_view import DoctorsView
from backend.models.rated_case_view import RatedCaseView
from backend.models.rating_body import QUESTIONS
from backend.models.run_view import RunView
from backend.services.session_replayer import SessionReplayer
from backend.services.target_names import TargetNames
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)

# Name CDSS gives the section of a case's presentation that holds the chief complaint.
CHIEF_COMPLAINT_SECTION = "Chief complaint"
# Target of a case in a file made before the cases table named one.
UNKNOWN_TARGET = "unknown"
# Columns of the ratings export before and after its question columns.
CSV_LEADING_COLUMNS = ("doctor_id", "doctor_name", "row_id", "position")
CSV_TRAILING_COLUMNS = ("review", "submitted_at")
# First characters a spreadsheet reads as the start of a formula.
FORMULA_STARTS = ("=", "+", "-", "@")
# Mark at the start of the export by which a spreadsheet reads it as UTF-8.
BYTE_ORDER_MARK = "\ufeff"


class AdminService:
    """Answers the admin's doctors, survey and ratings screens and the ratings export."""

    def __init__(self, data: CdssDataStore, ratings: RatingsStore,
                 replayer: SessionReplayer | None = None) -> None:
        """Bind the CDSS-data store, the ratings store, and the replayer that counts a journey's steps."""
        self._data = data
        self._ratings = ratings
        self._replayer = replayer or SessionReplayer(data)

    def doctors(self) -> DoctorsView:
        """Every doctor with the progress and the link state, and the survey's size."""
        positions = self._positions(self._data.cases())
        ratings = self._ratings.ratings()
        views = []
        for doctor in self._ratings.doctors():
            own = [rating for rating in ratings if rating.doctor_id == doctor.doctor_id]
            views.append(DoctorView(
                doctor_id=doctor.doctor_id,
                name=doctor.name,
                rated=sum(rating.row_id in positions for rating in own),
                last_rating_at=max((rating.submitted_at for rating in own), default=None),
                link_valid=doctor.revoked_at is None,
            ))
        return DoctorsView(total=len(positions), doctors=views)

    def add_doctor(self, name: str) -> DoctorLinkView:
        """Add a doctor with a new personal link; return the link's token, this once."""
        token = LinkToken.new()
        doctor_id = self._ratings.add_doctor(name, LinkToken.hashed(token))
        return DoctorLinkView(doctor_id=doctor_id, name=name, token=token)

    def new_link(self, doctor_id: int) -> DoctorLinkView:
        """Give a doctor a new personal link, which ends the earlier one.

        Raises ``NotFoundError`` for an unknown ``doctor_id``.
        """
        name = self._ratings.doctor_name(doctor_id)
        token = LinkToken.new()
        if name is None or not self._ratings.replace_link(doctor_id,
                                                          LinkToken.hashed(token)):
            raise NotFoundError(f"no doctor {doctor_id}")
        logger.info("AdminService: doctor %d has a new link.", doctor_id)
        return DoctorLinkView(doctor_id=doctor_id, name=name, token=token)

    def revoke(self, doctor_id: int) -> None:
        """End a doctor's personal link; the doctor and the ratings stay.

        Raises ``NotFoundError`` for an unknown ``doctor_id``.
        """
        if not self._ratings.revoke(doctor_id):
            raise NotFoundError(f"no doctor {doctor_id}")
        logger.info("AdminService: the link of doctor %d revoked.", doctor_id)

    def access(self) -> AccessView:
        """When the valid upload token and the valid Claude token were made."""
        made = self._ratings.access()
        return AccessView(upload_created_at=made.get(AccessKind.UPLOAD),
                          claude_created_at=made.get(AccessKind.CLAUDE))

    def new_access(self, kind: AccessKind) -> AccessTokenView:
        """Make a new access token of ``kind``, which ends the earlier one; return it, this once."""
        token = LinkToken.new()
        created_at = self._ratings.set_access(kind, LinkToken.hashed(token))
        return AccessTokenView(kind=kind, token=token, created_at=created_at)

    def survey(self) -> AdminSurveyView:
        """The run on the server and every case with its place in the survey."""
        cases = self._data.cases()
        positions = self._positions(cases)
        rated_by = Counter(rating.row_id for rating in self._ratings.ratings())
        meta = self._data.meta()
        run = RunView(
            run_label=meta["run_label"],
            cdss_commit=meta["cdss_commit"],
            target_name=TargetNames.of_run([case.get("target") for case in cases], self._data.target_names()),
            explainer_model=meta["explainer_model"],
            judge_model=meta["judge_model"],
            visits=len(cases),
            positive=sum(int(case["label"]) == 1 for case in cases),
        )
        return AdminSurveyView(
            run=run,
            doctors=len(self._ratings.doctors()),
            cases=[
                AdminCaseView(
                    row_id=case["row_id"],
                    target=self._short_target(case.get("target")),
                    age=case["age"],
                    gender=case["gender"],
                    chief_complaint=self._chief_complaint(int(case["row_id"])),
                    panels_recorded=case["panels_recorded"],
                    step_count=self._replayer.step_count(int(case["row_id"])),
                    words=self._words(int(case["row_id"])),
                    label=case["label"],
                    position=positions.get(int(case["row_id"])),
                    rated_by=rated_by[int(case["row_id"])],
                )
                for case in cases
            ],
        )

    def set_survey(self, row_ids: list[int]) -> AdminSurveyView:
        """Make these cases the survey, in this order; return the screen's new state.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data does not hold.
        """
        recorded = {int(case["row_id"]) for case in self._data.cases()}
        unknown = [row_id for row_id in row_ids if row_id not in recorded]
        if unknown:
            raise NotFoundError(f"no cases {unknown}")
        self._ratings.set_survey(row_ids)
        return self.survey()

    def ratings(self) -> AdminRatingsView:
        """Every rated or listed case with the judge's scores and each doctor's rating.

        The survey's cases come first in their order, then the rated cases
        outside the survey in ``row_id`` order.
        """
        cases = {int(case["row_id"]): case for case in self._data.cases()}
        positions = self._positions(list(cases.values()))
        names = {doctor.doctor_id: doctor.name for doctor in self._ratings.doctors()}
        by_case: dict[int, list[DoctorRatingView]] = {}
        for rating in self._ratings.ratings():
            by_case.setdefault(rating.row_id, []).append(DoctorRatingView(
                doctor_id=rating.doctor_id,
                doctor_name=names.get(rating.doctor_id, ""),
                scores=rating.scores,
                review=rating.review,
                submitted_at=rating.submitted_at,
            ))
        judge = self._data.judge_scores()
        outside = sorted(row_id for row_id in by_case
                         if row_id in cases and row_id not in positions)
        return AdminRatingsView(
            judge_model=self._data.meta()["judge_model"],
            doctors=len(names),
            cases=[
                RatedCaseView(
                    row_id=row_id,
                    position=positions.get(row_id),
                    age=cases[row_id]["age"],
                    gender=cases[row_id]["gender"],
                    chief_complaint=self._chief_complaint(row_id),
                    label=cases[row_id]["label"],
                    judge=judge.get(row_id, {}),
                    ratings=by_case.get(row_id, []),
                )
                for row_id in [*positions, *outside]
            ],
        )

    def ratings_csv(self) -> str:
        """The ratings as CSV text, one row per rating, with a column per question."""
        positions = self._positions(self._data.cases())
        names = {doctor.doctor_id: doctor.name for doctor in self._ratings.doctors()}
        text = io.StringIO(newline="")
        writer = csv.writer(text)
        writer.writerow([*CSV_LEADING_COLUMNS, *QUESTIONS, *CSV_TRAILING_COLUMNS])
        for rating in self._ratings.ratings():
            writer.writerow([
                rating.doctor_id,
                self._as_text(names.get(rating.doctor_id, "")),
                rating.row_id,
                positions.get(rating.row_id, ""),
                *(rating.scores.get(question, "") for question in QUESTIONS),
                self._as_text(rating.review or ""),
                rating.submitted_at,
            ])
        return BYTE_ORDER_MARK + text.getvalue()

    def _positions(self, cases: list[dict[str, Any]]) -> dict[int, int]:
        """The place of each of the survey's cases, as the doctors see them.

        The listed cases that CDSS-data holds, numbered from 1 in ``position``
        order. Any: a case row holds mixed column values.
        """
        recorded = {int(case["row_id"]) for case in cases}
        listed = [row_id for row_id in self._ratings.survey() if row_id in recorded]
        return {row_id: position for position, row_id in enumerate(listed, start=1)}

    @staticmethod
    def _short_target(target: str | None) -> str:
        """The short name of a case's target: "y1" of "y1_hospitalize"; ``UNKNOWN_TARGET`` for none."""
        return target.split("_", 1)[0] if target else UNKNOWN_TARGET

    def _chief_complaint(self, row_id: int) -> str | None:
        """The chief complaint of a case, from the presentation of its recorded snapshot."""
        episode = self._data.episode(row_id)
        if episode is None:
            return None
        for section in episode["snapshot"]["visible"]:
            if section["display_name"] == CHIEF_COMPLAINT_SECTION:
                return section["text"]
        return None

    def _words(self, row_id: int) -> int:
        """The words of the presentation of a case: every ``visible`` section of its recorded snapshot."""
        episode = self._data.episode(row_id)
        if episode is None:
            return 0
        return sum(len((section["text"] or "").split()) for section in episode["snapshot"]["visible"])

    @staticmethod
    def _as_text(value: str) -> str:
        """A cell a spreadsheet shows as text: a formula start goes behind an apostrophe."""
        return f"'{value}" if value.startswith(FORMULA_STARTS) else value
