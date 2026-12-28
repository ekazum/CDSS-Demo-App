"""``SurveyAssistant`` — what the cdss-survey MCP's tools answer: counts about the visits, and the survey chosen.

Every answer is numbers and ranges, and the names of the sub-policies:
never a visit's text, values or ``row_id``. A choice is written to the
survey by ``RatingsStore.choose_survey``, which keeps the earlier list for
one undo.
"""

import logging
import statistics
from collections import Counter
from typing import Any

from cdss_data import CdssDataStore

from backend.models.visit_filter import VisitFilter
from backend.services.visit_features import VisitFeatures
from backend.services.visit_index import VisitIndex
from backend.services.visit_picker import Order, VisitPicker
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)


class SurveyAssistant:
    """Answers the cdss-survey tools from the visit index and the ratings store."""

    def __init__(self, data: CdssDataStore, ratings: RatingsStore, index: VisitIndex,
                 picker: VisitPicker | None = None) -> None:
        """Bind the CDSS-data store, the ratings store, the visit index and the picker."""
        self._data = data
        self._ratings = ratings
        self._index = index
        self._picker = picker or VisitPicker()

    def describe(self) -> dict[str, Any]:
        """The run, its visits by outcome, the ranges to filter by, the sub-policies, and the survey.

        Any: a JSON answer of mixed values.
        """
        visits = self._index.visits()
        uses = Counter(name for visit in visits for name in visit.sub_policies)
        return {
            "run": self._data.meta().get("run_label"),
            "visits": len(visits),
            **self._outcomes(visits),
            "ranges": {
                "age": self._spread([visit.age for visit in visits]),
                "words": self._spread([visit.words for visit in visits]),
                "steps": self._spread([visit.steps for visit in visits]),
                "tests": self._spread([visit.tests for visit in visits]),
                "final_risk": self._spread([round(visit.final_risk, 3) for visit in visits]),
            },
            "sub_policies": {name: count for name, count in uses.most_common()},
            "prediction_right_at_50_percent": sum(self._picker.predicted_right(visit) for visit in visits),
            "survey": self.survey_summary(),
        }

    def count(self, rule: VisitFilter) -> dict[str, int]:
        """How many visits match ``rule``, by outcome. Raises ``ValueError`` for words that hold no word."""
        matching = self._matching(rule)
        return {"matching": len(matching), **self._outcomes(matching)}

    def choose(self, how_many: int, rule: VisitFilter, half_admitted: bool, order: Order,
               add: bool, seed: int) -> dict[str, Any]:
        """Choose ``how_many`` visits that match ``rule`` and make them the survey, or add them after it.

        Raises ``ValueError`` when too few match; nothing changes then. Any:
        a JSON answer of mixed values.
        """
        survey = self._listed()
        candidates = self._matching(rule)
        if add:
            candidates = [visit for visit in candidates if visit.row_id not in set(survey)]
        chosen = self._picker.pick(candidates, how_many, half_admitted, order, seed)
        row_ids = [visit.row_id for visit in chosen]
        new_survey = survey + row_ids if add else row_ids
        self._ratings.choose_survey(new_survey)
        logger.info("SurveyAssistant: %d visits chosen (%s); survey of %d.",
                    len(row_ids), "added" if add else "replaced", len(new_survey))
        return {
            "chosen": len(chosen),
            **self._outcomes(chosen),
            "words": self._spread([visit.words for visit in chosen]),
            "steps": self._spread([visit.steps for visit in chosen]),
            "survey": self.survey_summary(),
            "undo": "undo_choose puts back the survey as it was before this choice",
        }

    def undo(self) -> dict[str, Any]:
        """Put back the survey as it was before the last choice. Raises ``ValueError`` when there is none.

        Any: a JSON answer of mixed values.
        """
        if self._ratings.undo_survey() is None:
            raise ValueError("there is no earlier survey to put back")
        return self.survey_summary()

    def survey_summary(self) -> dict[str, Any]:
        """The survey as the doctors see it, in numbers. Any: a JSON answer of mixed values."""
        by_id = {visit.row_id: visit for visit in self._index.visits()}
        listed = [by_id[row_id] for row_id in self._listed() if row_id in by_id]
        rated = Counter(rating.row_id for rating in self._ratings.ratings())
        return {
            "visits": len(listed),
            **self._outcomes(listed),
            "words": self._spread([visit.words for visit in listed]),
            "steps": self._spread([visit.steps for visit in listed]),
            "visits_rated": sum(rated[visit.row_id] > 0 for visit in listed),
            "ratings": sum(rated[visit.row_id] for visit in listed),
            "doctors": len(self._ratings.doctors()),
        }

    def _matching(self, rule: VisitFilter) -> list[VisitFeatures]:
        """The visits that meet ``rule``."""
        text_ids = self._index.text_matches(rule.text, rule.text_match == "all") if rule.text else None
        rated = Counter(rating.row_id for rating in self._ratings.ratings())
        return self._picker.matching(self._index.visits(), rule, text_ids, rated, self._listed())

    def _listed(self) -> list[int]:
        """The survey's visits that CDSS-data holds, in order, as the doctors see them."""
        recorded = {int(case["row_id"]) for case in self._data.cases()}
        return [row_id for row_id in self._ratings.survey() if row_id in recorded]

    @staticmethod
    def _outcomes(visits: list[VisitFeatures]) -> dict[str, int]:
        """How many of the visits were admitted and how many not."""
        admitted = sum(visit.label == 1 for visit in visits)
        return {"admitted": admitted, "not_admitted": len(visits) - admitted}

    @staticmethod
    def _spread(values: list[float]) -> dict[str, float] | None:
        """The fewest, the median and the most of the values; ``None`` for none."""
        if not values:
            return None
        return {"min": min(values), "median": statistics.median(values), "max": max(values)}

