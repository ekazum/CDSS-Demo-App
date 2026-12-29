"""``VisitPicker`` — the visits that meet a ``VisitFilter``, and a choice of N, or of named visits, among them.

A choice is reproducible: "mixed" draws with ``random.Random(seed)`` from
the visits in ``row_id`` order, and with half positive it alternates the two
outcomes from a drawn start, so a visit's place in the survey says nothing
about its outcome. "fewest_words" takes the shortest presentations, in that
order.
"""

import logging
import random
from collections import Counter
from typing import Literal

from backend.models.visit_filter import VisitFilter
from backend.services.visit_features import VisitFeatures

logger = logging.getLogger(__name__)

# The final risk at and above which the prediction reads as positive.
PREDICTION_LINE = 0.5
# Most visits one choice may take.
MAX_CHOICE = 200

Order = Literal["mixed", "fewest_words"]


class VisitPicker:
    """Filters the visits and draws a choice among them."""

    @staticmethod
    def matching(visits: list[VisitFeatures], rule: VisitFilter, text_ids: set[int] | None,
                 rated: Counter[int], survey: list[int]) -> list[VisitFeatures]:
        """The visits that meet every condition of ``rule``, in ``row_id`` order.

        ``text_ids`` are the visits the word search found, ``None`` when the
        rule names no words; ``rated`` counts the ratings of each visit, and
        ``survey`` lists the survey's visits.
        """
        listed = set(survey)
        return [visit for visit in sorted(visits, key=lambda item: item.row_id)
                if VisitPicker._meets(visit, rule)
                and (text_ids is None or visit.row_id in text_ids)
                and (rule.rated == "any" or (rated[visit.row_id] > 0) == (rule.rated == "rated"))
                and (rule.in_survey == "any" or (visit.row_id in listed) == (rule.in_survey == "in"))]

    @staticmethod
    def pick(candidates: list[VisitFeatures], how_many: int, half_positive: bool, order: Order,
             seed: int) -> list[VisitFeatures]:
        """Choose ``how_many`` of the candidates, in the order the survey will list them.

        With ``half_positive`` an odd count takes one more negative visit.
        Raises ``ValueError`` for a count outside 1 to
        ``MAX_CHOICE`` and when too few candidates match, naming how many do.
        """
        if not 1 <= how_many <= MAX_CHOICE:
            raise ValueError(f"choose between 1 and {MAX_CHOICE} visits")
        positive = [visit for visit in candidates if visit.label == 1]
        negative = [visit for visit in candidates if visit.label != 1]
        wanted = (how_many // 2, how_many - how_many // 2) if half_positive else None
        enough = (len(positive) >= wanted[0] and len(negative) >= wanted[1]) if wanted else len(candidates) >= how_many
        if not enough:
            asked = f"{how_many} were asked" + (", half positive" if half_positive else "")
            raise ValueError(f"only {len(candidates)} visits match ({len(positive)} positive, "
                             f"{len(negative)} negative); {asked}; nothing was changed")
        rng = random.Random(seed)
        if order == "fewest_words":
            def shortest(group: list[VisitFeatures], count: int) -> list[VisitFeatures]:
                return sorted(group, key=lambda item: (item.words, item.row_id))[:count]
            chosen = (shortest(positive, wanted[0]) + shortest(negative, wanted[1]) if wanted
                      else shortest(candidates, how_many))
            return sorted(chosen, key=lambda item: (item.words, item.row_id))
        if not wanted:
            return rng.sample(candidates, how_many)
        drawn_positive = rng.sample(positive, wanted[0])
        drawn_negative = rng.sample(negative, wanted[1])
        first, second = (drawn_positive, drawn_negative) if rng.random() < 0.5 else (drawn_negative, drawn_positive)
        mixed = [visit for pair in zip(first, second) for visit in pair]
        return mixed + first[len(second):] + second[len(first):]

    @staticmethod
    def named(visits: list[VisitFeatures], row_ids: list[int]) -> list[VisitFeatures]:
        """The visits of these numbers, in the order given.

        Raises ``ValueError`` for no number, for a number given twice and for
        one CDSS-data does not hold, naming them.
        """
        if not row_ids:
            raise ValueError("name at least one visit; nothing was changed")
        repeated = sorted(row_id for row_id, count in Counter(row_ids).items() if count > 1)
        if repeated:
            raise ValueError(f"visits given twice: {repeated}; nothing was changed")
        by_id = {visit.row_id: visit for visit in visits}
        unknown = [row_id for row_id in row_ids if row_id not in by_id]
        if unknown:
            raise ValueError(f"no such visits: {unknown}; nothing was changed")
        return [by_id[row_id] for row_id in row_ids]

    @staticmethod
    def predicted_right(visit: VisitFeatures) -> bool:
        """Whether the final risk, read at ``PREDICTION_LINE``, agrees with the outcome."""
        return (visit.final_risk >= PREDICTION_LINE) == (visit.label == 1)

    @staticmethod
    def _meets(visit: VisitFeatures, rule: VisitFilter) -> bool:
        """Whether a visit meets the conditions of ``rule`` other than words, ratings and the survey."""
        def within(value: float, low: float | None, high: float | None) -> bool:
            return (low is None or value >= low) and (high is None or value <= high)
        return ((rule.target == "any" or visit.target == rule.target)
                and (rule.outcome == "any" or (visit.label == 1) == (rule.outcome == "positive"))
                and (rule.sex == "any" or visit.gender == rule.sex)
                and within(visit.age, rule.age_min, rule.age_max)
                and within(visit.words, rule.words_min, rule.words_max)
                and within(visit.steps, rule.steps_min, rule.steps_max)
                and within(visit.tests, rule.tests_min, rule.tests_max)
                and within(visit.final_risk, rule.risk_min, rule.risk_max)
                and (rule.sub_policy is None
                     or rule.sub_policy.casefold() in {name.casefold() for name in visit.sub_policies})
                and (rule.prediction == "any"
                     or VisitPicker.predicted_right(visit) == (rule.prediction == "right")))
