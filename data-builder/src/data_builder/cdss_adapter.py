"""``CdssAdapter`` — the seam to CDSS.

Every CDSS import of the repository belongs in this module. CDSS selects
nothing and publishes nothing here: it lists the visits, rolls and explains
the ones asked for, judges the explanations, and names the run. The episodes
and the scores land in ``explanation.db`` under ``DATA_BUILDER_WORK_DIR``,
written by CDSS's own explanation store.

The job runs from the root of the CDSS repository, where CDSS finds its
configuration files.
"""

import logging

from data_builder.candidate import Candidate
from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)


class CdssAdapter:
    """Calls the CDSS code that lists, explains, judges and names a run."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the record, the work directory and the CDSS config paths."""
        self._config = config
        self._record_dir = config.record_dir
        self._work_dir = config.work_dir

    def candidates(self) -> list[Candidate]:
        """Every test-split ED visit, as CDSS's patient index lists them.

        Calls ``PatientIndex.all_visits()``; ``y1`` becomes ``label``.
        """
        raise NotImplementedError

    def explain(self, row_ids: list[int]) -> None:
        """Roll the visits to the end of their episodes and explain them.

        Opens the record through ``BenchmarkRegistry``, builds
        ``EvaluationManager`` from the record's configuration, and calls
        ``explain_rows`` with the rows absent from the store.
        """
        raise NotImplementedError

    def episode_states(self) -> dict[int, int | None]:
        """The stored episodes: ``row_id`` to the step count of its journey.

        ``None`` marks an episode stored without an explanation. Reads
        ``ExplanationStore.episodes()``.
        """
        raise NotImplementedError

    def judge(self) -> None:
        """Score the stored explanations on every axis.

        Runs ``JudgeTask`` on the work directory; pairs already scored are
        left as they are.
        """
        raise NotImplementedError

    def run_identity(self) -> dict[str, str]:
        """The identity of the run, keyed by ``META_KEYS`` of ``CdssDataStore``.

        Read from the record's ``meta.json``, the CDSS commit, and the CDSS
        inference, explanation and LLM configurations.
        """
        raise NotImplementedError
