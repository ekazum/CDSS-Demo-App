"""``VisitIndex`` — every visit of the active CDSS-data in the terms the cdss-survey MCP chooses by.

Built on first use and again whenever ``cdss-data.db`` changes, as after an
upload, so it always describes the run the doctors see.
"""

import logging
import threading
from typing import Any

from cdss_data import CdssDataStore

from backend.models.case_kind import case_kind, control_type
from backend.services.session_replayer import SessionReplayer
from backend.services.visit_features import VisitFeatures
from backend.services.visit_numbers import VisitNumbers
from backend.store.visit_text_index import VisitTextIndex

logger = logging.getLogger(__name__)

# Name CDSS gives the section of a case's presentation that holds the chief complaint.
CHIEF_COMPLAINT_SECTION = "Chief complaint"
# Between the targets of a run of several, in the run's identity.
TARGET_SEPARATOR = ","
# Target of a visit whose own target CDSS-data does not name.
UNKNOWN_TARGET = "unknown"


class VisitIndex:
    """The features of each visit and the word index, kept in step with ``cdss-data.db``."""

    def __init__(self, data: CdssDataStore, replayer: SessionReplayer) -> None:
        """Bind the CDSS-data store and the replayer that reads the journeys."""
        self._data = data
        self._replayer = replayer
        self._lock = threading.Lock()
        self._built_for: tuple[int, int] | None = None
        self._visits: list[VisitFeatures] = []
        self._text = VisitTextIndex({})

    def visits(self) -> list[VisitFeatures]:
        """Every case of CDSS-data, in ``row_id`` order."""
        self._fresh()
        return list(self._visits)

    def text_matches(self, phrases: list[str], every: bool) -> set[int]:
        """The visits whose presentation or test results hold any of the phrases, or all of them."""
        self._fresh()
        return self._text.matching(phrases, every)

    def _fresh(self) -> None:
        """Build the index again when the file changed since it was built."""
        stat = self._data.path.stat()
        key = (stat.st_mtime_ns, stat.st_size)
        with self._lock:
            if key != self._built_for:
                self._build()
                self._built_for = key

    def _build(self) -> None:
        """Read every case, its presentation and its journey."""
        visits: list[VisitFeatures] = []
        documents: dict[int, str] = {}
        run_target = self._data.meta().get("target", "")
        cases = self._data.cases()
        numbers = VisitNumbers(cases)
        for case in cases:
            row_id = int(case["row_id"])
            episode = self._data.episode(row_id)
            if episode is None:
                continue
            summary = self._replayer.summary(row_id)
            sections = episode["snapshot"]["visible"]
            presentation = " ".join(str(section["text"] or "") for section in sections)
            visits.append(VisitFeatures(
                row_id=row_id,
                visit=numbers.of(row_id),
                kind=case_kind(case),
                control_type=control_type(case),
                target=self._short_target(str(case.get("target") or run_target)),
                label=int(case["label"]),
                age=int(case["age"]),
                gender=str(case["gender"]),
                chief_complaint=self._chief_complaint(sections),
                words=len(presentation.split()),
                steps=summary.steps,
                tests=summary.tests,
                sub_policies=summary.sub_policies,
                final_risk=summary.final_risk,
            ))
            documents[row_id] = f"{presentation} {summary.test_text}"
        self._visits = visits
        self._text = VisitTextIndex(documents)
        logger.info("VisitIndex: %d visits of run %s.", len(visits), self._data.meta().get("run_id"))

    @staticmethod
    def _short_target(target: str) -> str:
        """The short name of a target's label column: "y1" of "y1_hospitalize".

        ``UNKNOWN_TARGET`` for none and for a list of several, which does not
        say which one is the visit's.
        """
        if not target or TARGET_SEPARATOR in target:
            return UNKNOWN_TARGET
        return target.split("_", 1)[0]

    @staticmethod
    def _chief_complaint(sections: list[dict[str, Any]]) -> str | None:
        """The chief complaint among the presentation's sections. Any: a section is CDSS's decoded JSON."""
        for section in sections:
            if section["display_name"] == CHIEF_COMPLAINT_SECTION:
                return None if section["text"] is None else str(section["text"])
        return None
