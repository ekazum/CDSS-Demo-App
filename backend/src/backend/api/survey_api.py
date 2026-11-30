"""``SurveyApi`` — the survey routes: home state, the survey's cases and ratings."""

import logging

from fastapi import APIRouter, Depends

from backend.auth.link_authenticator import LinkAuthenticator
from backend.models.case_view import CaseView
from backend.models.rating_body import RatingBody
from backend.models.rating_view import RatingView
from backend.models.survey_view import SurveyView
from backend.services.survey_service import SurveyService

logger = logging.getLogger(__name__)


class SurveyApi:
    """Routes a doctor's survey requests to the survey service."""

    def __init__(self, survey: SurveyService,
                 authenticator: LinkAuthenticator) -> None:
        """Bind the service the routes call and the authenticator they sit behind."""
        self._survey = survey
        self._authenticator = authenticator

    def router(self) -> APIRouter:
        """The survey routes, each answered for the doctor of the link token."""
        router = APIRouter(tags=["survey"])
        doctor = Depends(self._authenticator.doctor_id)

        @router.get("/survey")
        def survey(doctor_id: int = doctor) -> SurveyView:
            """The doctor's survey state, as the home screen shows it."""
            return self._survey.survey(doctor_id)

        @router.get("/cases")
        def cases(doctor_id: int = doctor) -> list[CaseView]:
            """The survey's cases in their order."""
            return self._survey.cases(doctor_id)

        @router.get("/cases/{row_id}/rating")
        def rating(row_id: int, doctor_id: int = doctor) -> RatingView:
            """The doctor's stored rating of the case."""
            return self._survey.rating(doctor_id, row_id)

        @router.put("/cases/{row_id}/rating")
        def submit(row_id: int, body: RatingBody,
                   doctor_id: int = doctor) -> RatingView:
            """Store the doctor's rating of the case, replacing an earlier one."""
            return self._survey.submit(doctor_id, row_id, body.scores, body.review)

        return router
