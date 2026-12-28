"""``JourneySummary`` — what the cdss-survey MCP chooses a visit by, from its recorded journey."""

from dataclasses import dataclass


@dataclass(frozen=True)
class JourneySummary:
    """The steps the doctor sees, the tests, the sub-policies that ordered them, the final risk, and the tests' text.

    ``final_risk`` is the risk of the first target after the last step, or
    before any step when there is none. ``test_text`` joins the results of
    the tests, for the word search on the server; it never leaves it.
    """

    steps: int
    tests: int
    sub_policies: tuple[str, ...]
    final_risk: float
    test_text: str
