"""``DataBuilder`` — one stored CDSS run turned into ``cdss-data.db``.

Owns the pipeline: list the candidates, rank them, have CDSS explain the
visits the ranking calls for until half the case count stands per label,
have CDSS judge them, and publish the file. Resumable: a rerun finds the
episodes already stored and explains only the missing ones.
"""

import logging
from pathlib import Path

from data_builder.candidate import Candidate
from data_builder.case_selector import CaseSelector
from data_builder.cdss_adapter import CdssAdapter
from data_builder.data_builder_config import DataBuilderConfig
from data_builder.data_publisher import DataPublisher

logger = logging.getLogger(__name__)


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
        raise NotImplementedError

    def _walk(self, ranking: dict[int, list[Candidate]],
              states: dict[int, int | None],
              attempted: set[int]) -> tuple[list[Candidate], list[int]]:
        """One pass over the ranking: the visits taken, and the rows to explain.

        A visit whose explanation stands is taken, a visit with no stored
        episode is queued once per build, and every other visit is passed.
        """
        raise NotImplementedError

    def _case_rows(self, taken: list[Candidate],
                   states: dict[int, int | None]) -> list[dict[str, int | str]]:
        """One row of the ``cases`` table per taken visit."""
        raise NotImplementedError
