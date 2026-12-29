"""``SessionReplayer`` — the session contract, answered from a recorded episode.

A session is a case and the number of its steps revealed. The session id
carries both, ``<row_id>-<revealed>``, so the server keeps no session and
every request is answered from CDSS-data alone.

The doctor sees each step as the tests ordered together, a consultation,
or the decision. CDSS's hierarchical agent records each test as an
``acquire`` step of its own; the tests one action ordered share its visit
``step``. They make one step of the doctor's journey: the steps the CDSS
judge reads in its trace. The doctor sees a step by its number, never by
the sub-policy that ordered it. A step of an earlier CDSS format lists its
tests under ``members``. The doctor is given the final risk alone, once the
journey has ended: a journey need not record a risk on arrival or after a
step. This module is the one place that reads the CDSS
step dict.
"""

import logging
from typing import Any

from cdss_data import CdssDataStore

from backend.errors.conflict_error import ConflictError
from backend.errors.not_found_error import NotFoundError
from backend.models.session_view import SessionView
from backend.services.journey_summary import JourneySummary
from backend.services.target_names import TargetNames

logger = logging.getLogger(__name__)

# Separator of the two parts of a session id.
ID_SEPARATOR = "-"
# Most digits either part of a session id may hold.
MAX_ID_DIGITS = 18

# Kinds of the CDSS step dict that reveal no test.
CONSULT_KIND = "consult"
STOP_KIND = "stop"
# Kind of a step view that holds tests.
TESTS_KIND = "tests"
# Key of the CDSS step dict that lists the tests a step revealed, in the format where one step holds several.
TESTS_KEY = "members"
# Key of the CDSS step dict that numbers the visit step; the tests one action ordered share it.
STEP_KEY = "step"
# Key of the CDSS step dict that names the sub-policy that ordered the test, such as "initial_blood_tests".
GROUP_KEY = "group"


class SessionReplayer:
    """Starts, views, steps and explains the recorded journey of a case."""

    def __init__(self, data: CdssDataStore) -> None:
        """Bind the CDSS-data store the episodes are read from."""
        self._data = data

    def start(self, row_id: int) -> SessionView:
        """The session of a case with no step revealed: the presentation.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of,
        and ``ValueError`` for an episode with a step that lists no test.
        """
        episode = self._episode(row_id)
        return self._view(episode, self._journey(episode), 0)

    def view(self, session_id: str) -> SessionView:
        """The session as it stands.

        Raises ``NotFoundError`` for an id that names no session.
        """
        episode, journey, revealed = self._open(session_id)
        return self._view(episode, journey, revealed)

    def step(self, session_id: str) -> SessionView:
        """The session with one more step revealed, under its new id.

        Raises ``NotFoundError`` for an id that names no session and
        ``ConflictError`` once the episode has ended.
        """
        episode, journey, revealed = self._open(session_id)
        if revealed >= len(journey):
            raise ConflictError(f"the episode of session {session_id} has ended")
        return self._view(episode, journey, revealed + 1)

    def whole(self, row_id: int) -> SessionView:
        """The session of a case with every step revealed.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of.
        """
        episode = self._episode(row_id)
        journey = self._journey(episode)
        return self._view(episode, journey, len(journey))

    def account(self, row_id: int) -> str | None:
        """The explanation of a case, for the cdss-survey MCP; ``None`` when it has none.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of.
        """
        account = self._episode(row_id)["account"]
        return None if account is None else str(account)

    def step_count(self, row_id: int) -> int:
        """How many steps the doctor sees in the journey of a case.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of.
        """
        return len(self._journey(self._episode(row_id)))

    def summary(self, row_id: int) -> JourneySummary:
        """The journey of a case in the terms the cdss-survey MCP chooses by.

        Raises ``NotFoundError`` for a ``row_id`` CDSS-data holds no episode of.
        """
        episode = self._episode(row_id)
        journey = self._journey(episode)
        tests = [test for step in journey for test in step["tests"]]
        sub_policies = sorted({str(step[GROUP_KEY]) for step in episode["snapshot"]["steps"]
                               if step.get(GROUP_KEY)})
        return JourneySummary(
            steps=len(journey),
            tests=len(tests),
            sub_policies=tuple(sub_policies),
            final_risk=float(episode["snapshot"]["probs"][0]),
            test_text=" ".join(str(test.get("text") or "") for test in tests),
        )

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
        episode, journey, revealed = self._open(session_id)
        if revealed < len(journey):
            raise ConflictError(
                f"the episode of session {session_id} can still advance")
        account = episode["account"]
        if account is None:
            raise NotFoundError(f"no explanation of case {episode['row_id']}")
        return str(account)

    def _view(self, episode: dict[str, Any], journey: list[dict[str, Any]], revealed: int) -> SessionView:
        """The view of an episode with ``revealed`` of its steps.

        Any: the episode row holds CDSS's decoded JSON snapshot.
        """
        snapshot = episode["snapshot"]
        steps = journey[:revealed]
        ended = revealed == len(journey)
        return SessionView.model_validate({
            "session_id": f"{episode['row_id']}{ID_SEPARATOR}{revealed}",
            "row_id": episode["row_id"],
            "visible": snapshot["visible"],
            "steps": steps,
            "probs": snapshot["probs"] if ended else None,
            "alive": not ended,
            "termination_cause": snapshot.get("termination_cause") if ended else None,
            "target_names": TargetNames.of_case(self._target(int(episode["row_id"])), snapshot["target_names"]),
        })

    def _target(self, row_id: int) -> str | None:
        """The label column of the case's target; ``None`` when CDSS-data names none."""
        return next((case.get("target") for case in self._data.cases() if int(case["row_id"]) == row_id), None)

    def _journey(self, episode: dict[str, Any]) -> list[dict[str, Any]]:
        """The doctor's steps of an episode, numbered from 1: its recorded steps, those of one visit step joined.

        Any: the episode row holds CDSS's decoded JSON snapshot.
        """
        rounds = self._rounds(episode["snapshot"]["steps"])
        return [self._step(episode["row_id"], number, recorded)
                for number, recorded in enumerate(rounds, start=1)]

    @staticmethod
    def _rounds(recorded: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
        """The recorded steps in the rounds the doctor sees.

        A run of test steps that share a visit ``step``, the tests one action
        ordered, is one round, as in the trace the CDSS judge reads; every
        other step is a round of its own. Any: a step is CDSS's decoded JSON.
        """
        rounds: list[list[dict[str, Any]]] = []
        for step in recorded:
            visit_step = step.get(STEP_KEY)
            previous = rounds[-1][-1] if rounds else None
            if (visit_step is not None and previous is not None
                    and previous.get(STEP_KEY) == visit_step
                    and step["kind"] not in (CONSULT_KIND, STOP_KIND)
                    and previous["kind"] not in (CONSULT_KIND, STOP_KIND)):
                rounds[-1].append(step)
            else:
                rounds.append([step])
        return rounds

    @staticmethod
    def _step(row_id: int, number: int, recorded: list[dict[str, Any]]) -> dict[str, Any]:
        """One round of recorded steps as the doctor sees it, as step ``number``.

        A consultation and the decision keep their kind. Every other round is
        a ``tests`` step: the tests a recorded step lists under ``members``,
        or else the test of each recorded step. Raises ``ValueError`` for a
        round that names no test. Any: a step is CDSS's decoded JSON.
        """
        first = recorded[0]
        kind = first["kind"]
        tests: list[dict[str, Any]] = []
        if kind not in (CONSULT_KIND, STOP_KIND):
            kind = TESTS_KIND
            if first.get(TESTS_KEY):
                tests = first[TESTS_KEY]
            else:
                tests = [{"display_name": step["display_name"], "text": step.get("text")}
                         for step in recorded if step.get("display_name")]
            if not tests:
                raise ValueError(
                    f"step {number} of case {row_id} names no test")
        return {
            "index": number,
            "kind": kind,
            "tests": tests,
            "text": first.get("text") if kind == CONSULT_KIND else None,
        }

    def _open(self, session_id: str) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
        """The episode, the doctor's steps, and the number of them revealed, of a session id.

        Any: the episode row holds CDSS's decoded JSON snapshot.
        """
        row_id, revealed = self._parse(session_id)
        episode = self._episode(row_id)
        journey = self._journey(episode)
        if revealed > len(journey):
            raise NotFoundError(f"no session {session_id}")
        return episode, journey, revealed

    @staticmethod
    def _parse(session_id: str) -> tuple[int, int]:
        """The ``row_id`` and the number of steps revealed a session id names."""
        row_part, separator, revealed_part = session_id.rpartition(ID_SEPARATOR)
        parts = (row_part, revealed_part)
        # ASCII digits only: isdigit alone also accepts characters int() rejects.
        if not separator or not all(
                part.isascii() and part.isdigit() and len(part) <= MAX_ID_DIGITS
                for part in parts):
            raise NotFoundError(f"no session {session_id}")
        return int(row_part), int(revealed_part)

    def _episode(self, row_id: int) -> dict[str, Any]:
        """The recorded episode of a case. Any: the row holds CDSS's JSON."""
        episode = self._data.episode(row_id)
        if episode is None:
            raise NotFoundError(f"no case {row_id}")
        return episode
