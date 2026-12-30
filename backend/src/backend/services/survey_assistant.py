"""``SurveyAssistant`` — what the cdss-survey MCP's tools answer: the visits counted or listed, and the lists chosen.

``listing`` names visits by ``row_id``, with their chief complaint and
values, ``show`` gives one in full, and ``explanations`` the explanation
texts of many; every other answer is numbers and ranges, and the names of the
targets, sub-policies and doctors. Each doctor has a list. A choice is written by
``DoctorLists``, which keeps each ED visit with one doctor and the earlier
list for one undo.
"""

import logging
import statistics
from collections import Counter
from typing import Any

from cdss_data import CdssDataStore

from backend.errors.not_found_error import NotFoundError
from backend.models.case_kind import KindChoice
from backend.models.visit_filter import VisitFilter
from backend.services.doctor_lists import DoctorLists
from backend.services.session_replayer import SessionReplayer
from backend.services.visit_features import VisitFeatures
from backend.services.visit_index import VisitIndex
from backend.services.visit_picker import Order, VisitPicker
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)

# Most visits one listing returns.
MAX_LISTED = 200
# Explanations one call returns unless it asks for another number: about as much text as Claude takes in one answer.
EXPLAINED_AT_ONCE = 50


class SurveyAssistant:
    """Answers the cdss-survey tools from the visit index and the ratings store."""

    def __init__(self, data: CdssDataStore, ratings: RatingsStore, index: VisitIndex,
                 lists: DoctorLists | None = None, picker: VisitPicker | None = None,
                 replayer: SessionReplayer | None = None) -> None:
        """Bind the CDSS-data store, the ratings store, the visit index, the doctors' lists, the picker and the
        replayer that reads a journey."""
        self._data = data
        self._ratings = ratings
        self._index = index
        self._lists = lists or DoctorLists(data, ratings)
        self._picker = picker or VisitPicker()
        self._replayer = replayer or SessionReplayer(data)

    def describe(self) -> dict[str, Any]:
        """The run, its visits by target and outcome, the ranges to filter by, the sub-policies, and the lists.

        Any: a JSON answer of mixed values.
        """
        visits = self._index.visits()
        uses = Counter(name for visit in visits for name in visit.sub_policies)
        return {
            "run": self._data.meta().get("run_label"),
            "visits": len(visits),
            "targets": self._targets(visits),
            "kinds": self._kinds(visits),
            "control_types": self._control_types(visits),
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

    def count(self, rule: VisitFilter, doctor: int | str | None = None) -> dict[str, int]:
        """How many visits match ``rule``, by outcome; with a doctor, of those the doctor can still be given.

        Raises ``ValueError`` for words that hold no word and ``NotFoundError`` for an unknown doctor.
        """
        matching = self._offered(rule, doctor)
        return {"matching": len(matching), **self._outcomes(matching)}

    def listing(self, rule: VisitFilter, limit: int, offset: int,
                doctor: int | str | None = None) -> dict[str, Any]:
        """The visits that match ``rule``, one row each in ``row_id`` order: ``limit`` of them after ``offset``.

        ``matching`` counts them all; with a doctor, only visits the doctor
        can still be given. Raises ``ValueError`` for a ``limit``
        outside 1 to ``MAX_LISTED`` and a negative ``offset``. Any: a JSON
        answer of mixed values.
        """
        self._check_page(limit, offset)
        matching = self._offered(rule, doctor)
        holders = self._holders()
        rated = {rating.row_id for rating in self._ratings.ratings()}
        rows = [self._row(visit, holders.get(visit.row_id), visit.row_id in rated)
                for visit in matching[offset:offset + limit]]
        return {"matching": len(matching), "offset": offset, "listed": len(rows), "visits": rows}

    def show(self, row_id: int) -> dict[str, Any]:
        """One visit in full: its row as ``listing`` gives it, the presentation, every step, and the explanation.

        ``explanation`` is ``None`` for a visit without one. Raises
        ``NotFoundError`` for an unknown visit. Any: a JSON answer of mixed
        values.
        """
        visit = next((visit for visit in self._index.visits() if visit.row_id == row_id), None)
        if visit is None:
            raise NotFoundError(f"no visit {row_id}")
        journey = self._replayer.whole(row_id)
        rated = any(rating.row_id == row_id for rating in self._ratings.ratings())
        return {
            **self._row(visit, self._holders().get(row_id), rated),
            "presentation": [section.model_dump() for section in journey.visible],
            "journey": [step.model_dump() for step in journey.steps],
            "explanation": self._replayer.account(row_id),
        }

    def explanations(self, rule: VisitFilter, doctor: int | str | None, limit: int, offset: int) -> dict[str, Any]:
        """The number, kind and explanation of the visits that match ``rule``: ``limit`` of them after ``offset``.

        In ``row_id`` order; with a doctor, only the visits in that doctor's
        list, in its order. ``matching`` counts them all, and an explanation
        is ``None`` for a visit without one. Raises ``ValueError`` for a
        ``limit`` outside 1 to ``MAX_LISTED`` and a negative ``offset``, and
        ``NotFoundError`` for an unknown doctor. Any: a JSON answer of mixed
        values.
        """
        self._check_page(limit, offset)
        matching = self._matching(rule)
        if doctor is not None:
            by_id = {visit.row_id: visit for visit in matching}
            matching = [by_id[row_id] for row_id in self._lists.of(self._doctor(doctor)) if row_id in by_id]
        rows = [{"visit": visit.row_id, "kind": visit.kind, "explanation": self._replayer.account(visit.row_id)}
                for visit in matching[offset:offset + limit]]
        return {"matching": len(matching), "offset": offset, "listed": len(rows), "visits": rows}

    def choose(self, doctor: int | str, how_many: int | None, kinds: dict[KindChoice, int] | None, rule: VisitFilter,
               half_positive: bool, order: Order, add: bool, seed: int) -> dict[str, Any]:
        """Choose visits that match ``rule`` and make them the doctor's list, or add them after it.

        ``how_many`` visits, or the number of each kind in ``kinds``. Raises
        ``ValueError`` for both or neither, for ``half_positive`` with
        ``kinds``, and when too few match; nothing changes then. Any: a JSON
        answer of mixed values.
        """
        doctor_id = self._doctor(doctor)
        if kinds is not None and (how_many is not None or half_positive):
            raise ValueError("kinds goes without how_many and without half_positive")
        listed = self._lists.of(doctor_id) if add else []
        candidates = self._givable(self._matching(rule), doctor_id, listed)
        if kinds is not None:
            chosen = self._picker.pick_kinds(candidates, dict(kinds), order, seed)
        elif how_many is not None:
            chosen = self._picker.pick(candidates, how_many, half_positive, order, seed)
        else:
            raise ValueError("give how_many, or the number of each kind in kinds")
        return self._put(doctor_id, chosen, listed)

    def select(self, doctor: int | str, row_ids: list[int], add: bool) -> dict[str, Any]:
        """Make the visits of these numbers the doctor's list, in this order, or add them after it.

        Raises ``ValueError`` for a number that is unknown, given twice, or
        already in the list when adding, and ``ConflictError`` for a visit
        another doctor has; nothing changes then. Any: a JSON answer of mixed
        values.
        """
        doctor_id = self._doctor(doctor)
        listed = self._lists.of(doctor_id) if add else []
        chosen = self._picker.named(self._index.visits(), row_ids)
        already = [row_id for row_id in row_ids if row_id in set(listed)]
        if already:
            raise ValueError(f"already in the doctor's list: {already}; nothing was changed")
        return self._put(doctor_id, chosen, listed)

    def _put(self, doctor_id: int, chosen: list[VisitFeatures], listed: list[int]) -> dict[str, Any]:
        """Make the doctor's list ``listed`` and the chosen visits after it, keeping the earlier list for one undo.

        Any: a JSON answer of mixed values.
        """
        self._lists.save(doctor_id, [*listed, *(visit.row_id for visit in chosen)], undoable=True)
        logger.info("SurveyAssistant: %d visits chosen for doctor %d; list of %d.",
                    len(chosen), doctor_id, len(listed) + len(chosen))
        return {
            "chosen": len(chosen),
            "kinds": self._kinds(chosen),
            "control_types": self._control_types(chosen),
            **self._outcomes(chosen),
            "words": self._spread([visit.words for visit in chosen]),
            "steps": self._spread([visit.steps for visit in chosen]),
            "list": self.survey_summary(doctor_id),
            "undo": "undo_choose puts back this doctor's list as it was before this choice",
        }

    def undo(self, doctor: int | str) -> dict[str, Any]:
        """Put back the doctor's list as it was before the last choice.

        Raises ``ConflictError`` when there is none, or another doctor now has
        one of its visits. Any: a JSON answer of mixed values.
        """
        doctor_id = self._doctor(doctor)
        self._lists.undo(doctor_id)
        return self.survey_summary(doctor_id)

    def survey_summary(self, doctor: int | str | None = None) -> dict[str, Any]:
        """The lists in numbers: one doctor's, or all together with a line for each doctor.

        Any: a JSON answer of mixed values.
        """
        lists = self._lists.all()
        names = self._names()
        by_id = {visit.row_id: visit for visit in self._index.visits()}
        given = {(rating.doctor_id, rating.row_id) for rating in self._ratings.ratings()}
        rated = {doctor_id: sum((doctor_id, row_id) in given for row_id in row_ids)
                 for doctor_id, row_ids in lists.items()}
        shown = list(lists) if doctor is None else [self._doctor(doctor)]
        listed = [by_id[row_id] for doctor_id in shown for row_id in lists[doctor_id] if row_id in by_id]
        summary = {
            "visits": len(listed),
            "rated": sum(rated[doctor_id] for doctor_id in shown),
            "targets": self._targets(listed),
            "kinds": self._kinds(listed),
            "control_types": self._control_types(listed),
            **self._outcomes(listed),
            "words": self._spread([visit.words for visit in listed]),
            "steps": self._spread([visit.steps for visit in listed]),
        }
        if doctor is not None:
            return {"doctor": names[shown[0]], "number": shown[0], **summary}
        return {**summary, "doctors": [
            {"doctor": names[doctor_id], "number": doctor_id, "visits": len(row_ids), "rated": rated[doctor_id]}
            for doctor_id, row_ids in lists.items()]}

    def _doctor(self, doctor: int | str) -> int:
        """The ``doctor_id`` of a doctor given by number or by name, whatever the name's case.

        Raises ``NotFoundError`` for an unknown doctor, naming the doctors,
        and ``ValueError`` for a name two doctors share.
        """
        names = self._names()
        wanted = str(doctor).strip()
        if wanted.isdecimal() and int(wanted) in names:
            return int(wanted)
        found = [doctor_id for doctor_id, name in names.items() if name.strip().casefold() == wanted.casefold()]
        if len(found) > 1:
            raise ValueError(f"doctors {found} are all named {wanted!r}; give the number")
        if not found:
            raise NotFoundError(f"no doctor {wanted!r}; the doctors are "
                                f"{', '.join(f'{name} ({doctor_id})' for doctor_id, name in names.items()) or 'none'}")
        return found[0]

    def _names(self) -> dict[int, str]:
        """The name of every doctor, by ``doctor_id``."""
        return {doctor.doctor_id: doctor.name for doctor in self._ratings.doctors()}

    def _holders(self) -> dict[int, str]:
        """The name of the doctor whose list holds each case that is in one, by ``row_id``."""
        names = self._names()
        return {row_id: names[holder] for holder, row_ids in self._lists.all().items() for row_id in row_ids}

    def _offered(self, rule: VisitFilter, doctor: int | str | None) -> list[VisitFeatures]:
        """The visits that meet ``rule``; with a doctor, those that can still be added to the doctor's list."""
        matching = self._matching(rule)
        if doctor is None:
            return matching
        doctor_id = self._doctor(doctor)
        return self._givable(matching, doctor_id, self._lists.of(doctor_id))

    def _givable(self, visits: list[VisitFeatures], doctor_id: int, listed: list[int]) -> list[VisitFeatures]:
        """The visits the doctor may have beside the ``listed`` ones: no other doctor's, and no patient again."""
        free = self._lists.free(doctor_id)
        kept = {visit.visit for visit in self._index.visits() if visit.row_id in set(listed)}
        return [visit for visit in visits if visit.row_id in free and visit.visit not in kept]

    def _matching(self, rule: VisitFilter) -> list[VisitFeatures]:
        """The visits that meet ``rule``."""
        text_ids = self._index.text_matches(rule.text, rule.text_match == "all") if rule.text else None
        rated = Counter(rating.row_id for rating in self._ratings.ratings())
        listed = [row_id for row_ids in self._lists.all().values() for row_id in row_ids]
        return self._picker.matching(self._index.visits(), rule, text_ids, rated, listed)

    @staticmethod
    def _check_page(limit: int, offset: int) -> None:
        """Raise ``ValueError`` for a ``limit`` outside 1 to ``MAX_LISTED`` and for a negative ``offset``."""
        if not 1 <= limit <= MAX_LISTED:
            raise ValueError(f"list between 1 and {MAX_LISTED} visits at a time")
        if offset < 0:
            raise ValueError("offset must be 0 or more")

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
    def _kinds(visits: list[VisitFeatures]) -> dict[str, int]:
        """How many of the visits are of each kind."""
        return dict(sorted(Counter(visit.kind for visit in visits).items()))

    @staticmethod
    def _control_types(visits: list[VisitFeatures]) -> dict[str, int]:
        """How many of the visits are of each control type."""
        return dict(sorted(Counter(visit.control_type for visit in visits if visit.control_type is not None).items()))

    @staticmethod
    def _row(visit: VisitFeatures, holder: str | None, rated: bool) -> dict[str, Any]:
        """One visit as ``listing`` shows it. Any: a JSON row of mixed values."""
        return {
            "visit": visit.row_id,
            "target": visit.target,
            "kind": visit.kind,
            "control_type": visit.control_type,
            "label": visit.label,
            "age": visit.age,
            "sex": visit.gender,
            "chief_complaint": visit.chief_complaint,
            "steps": visit.steps,
            "tests": visit.tests,
            "words": visit.words,
            "final_risk": round(visit.final_risk, 3),
            "in_survey": holder is not None,
            "doctor": holder,
            "rated": rated,
        }

    @staticmethod
    def _spread(values: list[float]) -> dict[str, float] | None:
        """The fewest, the median and the most of the values; ``None`` for none."""
        if not values:
            return None
        return {"min": min(values), "median": statistics.median(values), "max": max(values)}

