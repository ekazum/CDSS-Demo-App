"""``DataBuilder`` — the saved explanations of finished CDSS runs in one ``cdss-data.db``.

Owns the pipeline: read what each target's run saved, keep the episodes
that have an explanation, every judge score and a true label, number them
by visit and target, and publish them as one file.
"""

import dataclasses
import logging
import math
from pathlib import Path
from typing import Any

from data_builder.candidate import Candidate
from data_builder.cdss_adapter import CdssAdapter
from data_builder.data_builder_config import DataBuilderConfig
from data_builder.data_publisher import DataPublisher

logger = logging.getLogger(__name__)

# The judge's scores of a case, as (axis, arm); the other arms are controls.
REQUIRED_SCORES = frozenset({("faithful", "matched"), ("clinical", "matched"), ("order", "trace")})
# A case number is the visit number followed by the one digit of the target.
DIGIT_BASE = 10
# Key of the snapshot under which CDSS's survey task names the trace it built; the agent's own have none.
SURVEY_KIND_KEY = "survey_kind"
# Kind of a case by that name: another patient's tests and the reversed order are both controls.
AGENT_KIND = "agent"
CONTROL_KIND = "control"
CASE_KINDS = {"real": "real", "other_tests": CONTROL_KIND, "reversed": CONTROL_KIND}


class DataBuilder:
    """Orchestrates the build of CDSS-data from the runs' saved explanations."""

    def __init__(
        self,
        config: DataBuilderConfig,
        adapter: CdssAdapter | None = None,
        publisher: DataPublisher | None = None,
    ) -> None:
        """Bind the configuration and the sub-classes; tests inject fakes."""
        self._targets = list(config.DATA_BUILDER_RUNS)
        self._adapter = adapter or CdssAdapter(config)
        self._publisher = publisher or DataPublisher(config)

    def build(self) -> Path:
        """Build and publish the file; return the path of ``cdss-data.db``.

        Any: the rows of CDSS's explanation store. Raises ``RuntimeError``
        when a target is left without a case.
        """
        # Read first: a missing record or an unknown target stops the build here.
        meta = self._adapter.run_identity()
        digits = self._adapter.target_digits()
        saved = {target: self._adapter.saved(target) for target in self._targets}
        complete = {target: self._complete(*saved[target]) for target in self._targets}
        candidates = self._adapter.candidates(complete)
        episodes: list[dict[str, Any]] = []
        judged: list[dict[str, Any]] = []
        cases: list[dict[str, Any]] = []
        for target in self._targets:
            kept = candidates[target]
            self._report(target, len(saved[target][0]), len(complete[target]), kept)
            digit = digits[target]
            for episode in saved[target][0]:
                if episode["row_id"] in kept:
                    numbered = self._numbered_episode(episode, digit)
                    episodes.append(numbered)
                    cases.append(self._case_row(kept[episode["row_id"]], numbered, target))
            judged.extend(self._numbered_score(row, digit)
                          for row in saved[target][1] if row["row_id"] in kept)
        source = self._adapter.write(self._publisher.staging_dir(), episodes, judged)
        return self._publisher.publish(source, meta, cases)

    @staticmethod
    def _complete(episodes: list[dict[str, Any]], judged: list[dict[str, Any]]) -> list[int]:
        """The visits with an explanation and a named score on every axis.

        Any: the rows of CDSS's explanation store.
        """
        scored: dict[int, set[tuple[str, str]]] = {}
        for row in judged:
            if not math.isnan(row["score"]):
                scored.setdefault(row["row_id"], set()).add((row["axis"], row["arm"]))
        return [episode["row_id"] for episode in episodes
                if episode["account"] and REQUIRED_SCORES <= scored.get(episode["row_id"], set())]

    @staticmethod
    def _case_number(row_id: int, digit: int) -> int:
        """The visit number followed by the digit of the target."""
        return row_id * DIGIT_BASE + digit

    @classmethod
    def _numbered_episode(cls, episode: dict[str, Any], digit: int) -> dict[str, Any]:
        """The episode under its case number, in the row and in its snapshot.

        Any: a row of CDSS's explanation store, with its decoded snapshot.
        """
        number = cls._case_number(episode["row_id"], digit)
        return {**episode, "row_id": number,
                "snapshot": {**episode["snapshot"], "row_id": number}}

    @classmethod
    def _numbered_score(cls, row: dict[str, Any], digit: int) -> dict[str, Any]:
        """The score under the case numbers of its trace and of the scored account.

        Any: a row of CDSS's explanation store.
        """
        return {**row, "row_id": cls._case_number(row["row_id"], digit),
                "account_row_id": cls._case_number(row["account_row_id"], digit)}

    @staticmethod
    def _case_row(candidate: Candidate, episode: dict[str, Any], target: str) -> dict[str, Any]:
        """The row of the ``cases`` table of one numbered episode of ``target``.

        Any: a row of CDSS's explanation store, with its decoded snapshot.
        """
        made = episode["snapshot"].get(SURVEY_KIND_KEY)
        kind = AGENT_KIND if made is None else CASE_KINDS[made]
        return {**dataclasses.asdict(candidate), "row_id": episode["row_id"], "target": target,
                "kind": kind, "control_type": made if kind == CONTROL_KIND else None,
                "step_count": len(episode["snapshot"]["steps"])}

    @staticmethod
    def _report(target: str, saved: int, complete: int, kept: dict[int, Candidate]) -> None:
        """Log what was kept of one run. Raises ``RuntimeError`` when nothing was."""
        if not kept:
            raise RuntimeError(f"{target}: none of the {saved} saved episodes makes a case")
        positive = sum(candidate.label for candidate in kept.values())
        logger.info("DataBuilder: %s: %d saved, %d with every score, %d cases, %d positive.",
                    target, saved, complete, len(kept), positive)
