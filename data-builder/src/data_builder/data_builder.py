"""``DataBuilder`` — one stored CDSS run turned into ``cdss-data.db``.

Owns the pipeline: list the candidates, rank them, have CDSS explain the
visits the ranking calls for until half the case count stands per label,
have CDSS judge them, and publish the file. Resumable: a rerun finds the
episodes already stored and explains only the missing ones.
"""

import dataclasses
import logging
from pathlib import Path

from data_builder.candidate import Candidate
from data_builder.case_selector import CaseSelector
from data_builder.cdss_adapter import CdssAdapter
from data_builder.data_builder_config import DataBuilderConfig
from data_builder.data_publisher import DataPublisher

logger = logging.getLogger(__name__)

# The values of the target label; each gets half the cases.
LABELS = (0, 1)


class DataBuilder:
    """Orchestrates the build of CDSS-data from one stored run."""

    def __init__(
        self,
        config: DataBuilderConfig,
        adapter: CdssAdapter | None = None,
        selector: CaseSelector | None = None,
        publisher: DataPublisher | None = None,
    ) -> None:
        """Bind the configuration and the sub-classes; tests inject fakes."""
        self._config = config
        self._adapter = adapter or CdssAdapter(config)
        self._selector = selector or CaseSelector(config)
        self._publisher = publisher or DataPublisher(config)

    def build(self) -> Path:
        """Build and publish the file; return the path of ``cdss-data.db``.

        Raises ``RuntimeError`` when the visits of a label run out before
        half the case count stands.
        """
        # Read first: a record that cannot name its run stops the build here.
        meta = self._adapter.run_identity()
        ranking = self._selector.rank(self._adapter.candidates())
        attempted: set[int] = set()
        while True:
            states = self._adapter.episode_states()
            taken, queued = self._walk(ranking, states, attempted)
            if not queued:
                break
            logger.info("DataBuilder: %d cases stand, %d visits to explain.",
                        len(taken), len(queued))
            attempted.update(queued)
            self._adapter.explain(queued)
        self._adapter.judge()
        return self._publisher.publish(meta, self._case_rows(taken, states))

    def _walk(self, ranking: dict[int, list[Candidate]],
              states: dict[int, int | None],
              attempted: set[int]) -> tuple[list[Candidate], list[int]]:
        """One pass over the ranking: the visits taken, and the rows to explain.

        A visit whose explanation stands is taken, a visit with no stored
        episode is queued once per build, and every other visit is passed.
        Raises ``RuntimeError`` for a label whose visits end before half
        the case count is taken or queued.
        """
        half = self._config.DATA_BUILDER_CASE_COUNT // len(LABELS)
        taken: list[Candidate] = []
        queued: list[int] = []
        for label in LABELS:
            label_taken, label_queued = self._walk_label(
                ranking.get(label, []), states, attempted, half)
            if len(label_taken) + len(label_queued) < half:
                raise RuntimeError(
                    f"label {label}: the visits ended with {len(label_taken)} "
                    f"cases standing and {len(label_queued)} to explain; "
                    f"{half} are needed")
            taken.extend(label_taken)
            queued.extend(label_queued)
        return taken, queued

    @staticmethod
    def _walk_label(visits: list[Candidate], states: dict[int, int | None],
                    attempted: set[int],
                    half: int) -> tuple[list[Candidate], list[int]]:
        """One label's list from the top, until ``half`` are taken or queued."""
        taken: list[Candidate] = []
        queued: list[int] = []
        for visit in visits:
            if len(taken) + len(queued) == half:
                break
            if states.get(visit.row_id) is not None:
                taken.append(visit)
            elif visit.row_id not in states and visit.row_id not in attempted:
                queued.append(visit.row_id)
        return taken, queued

    @staticmethod
    def _case_rows(taken: list[Candidate],
                   states: dict[int, int | None]) -> list[dict[str, int | str]]:
        """One row of the ``cases`` table per taken visit."""
        rows: list[dict[str, int | str]] = []
        for visit in taken:
            step_count = states[visit.row_id]
            assert isinstance(step_count, int)  # type narrowing — not a runtime guard
            rows.append({**dataclasses.asdict(visit), "step_count": step_count})
        return rows
