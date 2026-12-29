"""``VisitNumbers`` — which cases of CDSS-data are the same ED visit."""

from typing import Any

# In CDSS-data whose cases name a target, a case number is the visit's number and one more digit.
CASES_PER_VISIT = 10


class VisitNumbers:
    """Gives the number of the ED visit a case belongs to; one visit may be a case for each target."""

    def __init__(self, cases: list[dict[str, Any]]) -> None:
        """Read from the case rows whether they number a visit's cases. Any: a row holds mixed column values."""
        self._numbered = any(case.get("target") for case in cases)

    def of(self, row_id: int) -> int:
        """The visit of a case: the case itself in a file made before cases named a target."""
        return row_id // CASES_PER_VISIT if self._numbered else row_id
