"""``SessionReplayer`` — the session contract, answered from a recorded episode.

A session is a case and the number of its steps revealed. The session id
carries both, ``<row_id>-<revealed>``, so the server keeps no session and
every request is answered from CDSS-data alone.

The doctor sees each recorded step as tests done together, a consultation,
or the decision. This module is the one place that reads the CDSS step dict.
"""

import logging
from typing import Any

from cdss_data import CdssDataStore

from backend.errors.conflict_error import ConflictError
from backend.errors.not_found_error import NotFoundError
from backend.models.session_view import SessionView

logger = logging.getLogger(__name__)

# Separator of the two parts of a session id.
ID_SEPARATOR = "-"

# Kinds of the CDSS step dict that reveal no test.
CONSULT_KIND = "consult"
STOP_KIND = "stop"
# Kind of a step view that holds tests.
TESTS_KIND = "tests"
# Key of the CDSS step dict that lists the tests a step revealed.
TESTS_KEY = "members"


class SessionReplayer:
    """Starts, views, steps and explains the recorded journey of a case."""

    def __init__(self, data: CdssDataStore) -> None:
        """Bind the CDSS-data store the episodes are read from."""
        self._data = data

    def start(self, row_id: int) -> SessionView:
        """The session of a case with no step revealed: the presentation.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of.
        """
        return self._view(self._episode(row_id), 0)

    def view(self, session_id: str) -> SessionView:
        """The session as it stands.

        Raises ``NotFoundError`` for an id that names no session.
        """
        episode, revealed = self._open(session_id)
        return self._view(episode, revealed)

    def step(self, session_id: str) -> SessionView:
        """The session with one more step revealed, under its new id.

        Raises ``NotFoundError`` for an id that names no session and
        ``ConflictError`` once the episode has ended.
        """
        episode, revealed = self._open(session_id)
        if revealed >= len(episode["snapshot"]["steps"]):
            raise ConflictError(f"the episode of session {session_id} has ended")
        return self._view(episode, revealed + 1)

    def row_id(self, session_id: str) -> int:
        """The case a session id names.

        Raises ``NotFoundError`` for an id of another form.
        """
        return self._parse(session_id)[0]

    def explain(self, session_id: str) -> str:
        """The explanation of the episode.

        Raises ``NotFoundError`` for an id that names no session and for an
        episode without an explanation, and ``ConflictError`` while the
        episode can still advance.
        """
        episode, revealed = self._open(session_id)
        if revealed < len(episode["snapshot"]["steps"]):
            raise ConflictError(
                f"the episode of session {session_id} can still advance")
        account = episode["account"]
        if account is None:
            raise NotFoundError(f"no explanation of case {episode['row_id']}")
        return str(account)

    def _view(self, episode: dict[str, Any], revealed: int) -> SessionView:
        """The view of an episode with ``revealed`` of its recorded steps.

        Any: the episode row holds CDSS's decoded JSON snapshot.
        """
        snapshot = episode["snapshot"]
        recorded = snapshot["steps"]
        steps = [self._step(episode["row_id"], step)
                 for step in recorded[:revealed]]
        ended = revealed == len(recorded)
        return SessionView.model_validate({
            "session_id": f"{episode['row_id']}{ID_SEPARATOR}{revealed}",
            "row_id": episode["row_id"],
            "visible": snapshot["visible"],
            "steps": steps,
            "baseline_probs": snapshot["baseline_probs"],
            "probs": steps[-1]["probs_after"] if steps else snapshot["baseline_probs"],
            "cost_spent": sum(step["cost"] for step in steps),
            "duration_spent": sum(step["duration"] for step in steps),
            "alive": not ended,
            "termination_cause": snapshot["termination_cause"] if ended else None,
            "target_names": snapshot["target_names"],
        })

    @staticmethod
    def _step(row_id: int, step: dict[str, Any]) -> dict[str, Any]:
        """One recorded step as the doctor sees it.

        A consultation and the decision keep their kind. Every other step is
        a ``tests`` step holding the tests the CDSS step lists, under the
        name CDSS gave the step. Raises ``ValueError`` for such a step that
        lists no test. Any: the step is CDSS's decoded JSON.
        """
        kind = step["kind"]
        tests: list[dict[str, Any]] = []
        if kind not in (CONSULT_KIND, STOP_KIND):
            kind = TESTS_KIND
            tests = step.get(TESTS_KEY) or []
            if not tests:
                raise ValueError(
                    f"step {step['index']} of case {row_id} lists no test")
        return {
            "index": step["index"],
            "kind": kind,
            "display_name": step.get("display_name") if tests else None,
            "tests": tests,
            "text": step.get("text") if kind == CONSULT_KIND else None,
            "cost": step["cost"],
            "duration": step["duration"],
            "probs_before": step["probs_before"],
            "probs_after": step["probs_after"],
        }

    def _open(self, session_id: str) -> tuple[dict[str, Any], int]:
        """The episode and the number of steps revealed a session id names.

        Any: the episode row holds CDSS's decoded JSON snapshot.
        """
        row_id, revealed = self._parse(session_id)
        episode = self._episode(row_id)
        if revealed > len(episode["snapshot"]["steps"]):
            raise NotFoundError(f"no session {session_id}")
        return episode, revealed

    @staticmethod
    def _parse(session_id: str) -> tuple[int, int]:
        """The ``row_id`` and the number of steps revealed a session id names."""
        row_part, separator, revealed_part = session_id.rpartition(ID_SEPARATOR)
        if not separator or not row_part.isdigit() or not revealed_part.isdigit():
            raise NotFoundError(f"no session {session_id}")
        return int(row_part), int(revealed_part)

    def _episode(self, row_id: int) -> dict[str, Any]:
        """The recorded episode of a case. Any: the row holds CDSS's JSON."""
        episode = self._data.episode(row_id)
        if episode is None:
            raise NotFoundError(f"no case {row_id}")
        return episode
