"""``CaseSelector`` — the order in which ED visits become survey cases.

Ranks the visits of each label, the fullest first. Visits of equal fullness
follow a seeded permutation, so the ranking depends on the split and the
seed alone: every build walks the same order, and a larger case count
extends it.
"""

import logging

from data_builder.candidate import Candidate
from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)


class CaseSelector:
    """Ranks the candidates of each label by the number of recorded panels."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the seed of the order among visits of equal fullness."""
        self._seed = config.DATA_BUILDER_SELECTION_SEED

    def rank(self, candidates: list[Candidate]) -> dict[int, list[Candidate]]:
        """The candidates of each label, the fullest first.

        Returns ``{label: [Candidate, ...]}``. The order of ``candidates``
        has no effect on the result.
        """
        raise NotImplementedError
