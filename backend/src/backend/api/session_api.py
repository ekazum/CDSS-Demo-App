"""``SessionApi`` — the journey routes: the session contract over HTTP."""

import logging

from fastapi import APIRouter, Depends

from backend.auth.link_authenticator import LinkAuthenticator
from backend.models.explain_view import ExplainView
from backend.models.session_start import SessionStart
from backend.models.session_view import SessionView
from backend.services.session_replayer import SessionReplayer
from backend.services.survey_service import SurveyService

logger = logging.getLogger(__name__)


class SessionApi:
    """Routes a doctor's journey requests to the session replayer.

    Every route answers only for a case that is open to the doctor in the
    survey's order.
    """

    def __init__(self, replayer: SessionReplayer, survey: SurveyService,
                 authenticator: LinkAuthenticator) -> None:
        """Bind the replayer the routes call, the survey and the authenticator."""
        self._replayer = replayer
        self._survey = survey
        self._authenticator = authenticator

    def router(self) -> APIRouter:
        """The session routes, each answered for the doctor of the link token."""
        router = APIRouter(prefix="/sessions", tags=["journey"])
        doctor = Depends(self._authenticator.doctor_id)

        @router.post("", status_code=201)
        def start(body: SessionStart, doctor_id: int = doctor) -> SessionView:
            """Open a session on a case: the presentation, no step revealed."""
            self._survey.check_open(doctor_id, body.row_id)
            return self._replayer.start(body.row_id)

        @router.get("/{session_id}")
        def view(session_id: str, doctor_id: int = doctor) -> SessionView:
            """The session as it stands."""
            self._check_open(doctor_id, session_id)
            return self._replayer.view(session_id)

        @router.post("/{session_id}/step")
        def step(session_id: str, doctor_id: int = doctor) -> SessionView:
            """Reveal the next step of the journey."""
            self._check_open(doctor_id, session_id)
            return self._replayer.step(session_id)

        @router.post("/{session_id}/explain")
        def explain(session_id: str, doctor_id: int = doctor) -> ExplainView:
            """The explanation of the ended episode."""
            self._check_open(doctor_id, session_id)
            return ExplainView(text=self._replayer.explain(session_id))

        return router

    def _check_open(self, doctor_id: int, session_id: str) -> None:
        """Pass for a session whose case is open to the doctor."""
        self._survey.check_open(doctor_id, self._replayer.row_id(session_id))
