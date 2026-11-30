"""``CaseSelector`` — the order in which ED visits become survey cases.

Ranks the visits of each label, the fullest first. Visits of equal fullness
follow a seeded permutation, so the ranking depends on the split and the
seed alone: every build walks the same order, and a larger case count
extends it.
"""

import logging

import numpy as np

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
        groups: dict[int, list[Candidate]] = {}
        for candidate in sorted(candidates, key=lambda visit: visit.row_id):
            groups.setdefault(candidate.label, []).append(candidate)
        ranking = {label: self._ordered(label, groups[label])
                   for label in sorted(groups)}
        for label, visits in ranking.items():
            logger.info("CaseSelector: %d visits of label %d ranked.",
                        len(visits), label)
        return ranking

    def _ordered(self, label: int, group: list[Candidate]) -> list[Candidate]:
        """One label's visits: a seeded permutation, then the fullest first.

        ``group`` arrives in ``row_id`` order. The sort is stable, so the
        permutation decides the order among visits of equal fullness.
        """
        rng = np.random.default_rng([self._seed, label])
        permuted = [group[int(position)]
                    for position in rng.permutation(len(group))]
        return sorted(permuted, key=lambda visit: -visit.panels_recorded)
