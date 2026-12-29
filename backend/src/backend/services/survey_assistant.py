"""``SurveyAssistant`` — what the cdss-survey MCP's tools answer: the visits counted or listed, and the survey chosen.

``listing`` names visits by ``row_id``, with their chief complaint and
values; every other answer is numbers and ranges, and the names of the
targets and sub-policies. A choice is written to the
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

# Most visits one listing returns.
MAX_LISTED = 200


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
        """The run, its visits by target and outcome, the ranges to filter by, the sub-policies, and the survey.

        Any: a JSON answer of mixed values.
        """
        visits = self._index.visits()
        uses = Counter(name for visit in visits for name in visit.sub_policies)
        return {
            "run": self._data.meta().get("run_label"),
            "visits": len(visits),
            "targets": self._targets(visits),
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

    def listing(self, rule: VisitFilter, limit: int, offset: int) -> dict[str, Any]:
        """The visits that match ``rule``, one row each in ``row_id`` order: ``limit`` of them after ``offset``.

        ``matching`` counts them all. Raises ``ValueError`` for a ``limit``
        outside 1 to ``MAX_LISTED`` and a negative ``offset``. Any: a JSON
        answer of mixed values.
        """
        if not 1 <= limit <= MAX_LISTED:
            raise ValueError(f"list between 1 and {MAX_LISTED} visits at a time")
        if offset < 0:
            raise ValueError("offset must be 0 or more")
        matching = self._matching(rule)
        survey = set(self._listed())
        rated = {rating.row_id for rating in self._ratings.ratings()}
        rows = [self._row(visit, visit.row_id in survey, visit.row_id in rated)
                for visit in matching[offset:offset + limit]]
        return {"matching": len(matching), "offset": offset, "listed": len(rows), "visits": rows}

    def choose(self, how_many: int, rule: VisitFilter, half_positive: bool, order: Order,
               add: bool, seed: int) -> dict[str, Any]:
        """Choose ``how_many`` visits that match ``rule`` and make them the survey, or add them after it.

        Raises ``ValueError`` when too few match; nothing changes then. Any:
        a JSON answer of mixed values.
        """
        survey = self._listed()
        candidates = self._matching(rule)
        if add:
            candidates = [visit for visit in candidates if visit.row_id not in set(survey)]
        chosen = self._picker.pick(candidates, how_many, half_positive, order, seed)
        return self._put(chosen, survey, add)

    def select(self, row_ids: list[int], add: bool) -> dict[str, Any]:
        """Make the visits of these numbers the survey, in this order, or add them after it.

        Raises ``ValueError`` for a number that is unknown, given twice, or
        already in the survey when adding; nothing changes then. Any: a JSON
        answer of mixed values.
        """
        survey = self._listed()
        chosen = self._picker.named(self._index.visits(), row_ids)
        already = [row_id for row_id in row_ids if row_id in set(survey)] if add else []
        if already:
            raise ValueError(f"already in the survey: {already}; nothing was changed")
        return self._put(chosen, survey, add)

    def _put(self, chosen: list[VisitFeatures], survey: list[int], add: bool) -> dict[str, Any]:
        """Make the chosen visits the survey, or add them after ``survey``, keeping the earlier list for one undo.

        Any: a JSON answer of mixed values.
        """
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
            "targets": self._targets(listed),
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
        """How many of the visits are positive for their target and how many negative."""
        positive = sum(visit.label == 1 for visit in visits)
        return {"positive": positive, "negative": len(visits) - positive}

    @staticmethod
    def _targets(visits: list[VisitFeatures]) -> dict[str, int]:
        """How many of the visits each target has, by its short name."""
        return dict(sorted(Counter(visit.target for visit in visits).items()))

    @staticmethod
    def _row(visit: VisitFeatures, in_survey: bool, rated: bool) -> dict[str, Any]:
        """One visit as ``listing`` shows it. Any: a JSON row of mixed values."""
        return {
            "visit": visit.row_id,
            "target": visit.target,
            "label": visit.label,
            "age": visit.age,
            "sex": visit.gender,
            "chief_complaint": visit.chief_complaint,
            "steps": visit.steps,
            "tests": visit.tests,
            "words": visit.words,
            "final_risk": round(visit.final_risk, 3),
            "in_survey": in_survey,
            "rated": rated,
        }

    @staticmethod
    def _spread(values: list[float]) -> dict[str, float] | None:
        """The fewest, the median and the most of the values; ``None`` for none."""
        if not values:
            return None
        return {"min": min(values), "median": statistics.median(values), "max": max(values)}

