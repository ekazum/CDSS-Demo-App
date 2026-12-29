"""``TargetNames`` — the name a doctor and the admin read for a prediction target."""

import logging

logger = logging.getLogger(__name__)

# The name of each target, by its label column in CDSS-data.
NAMES = {
    "y1_hospitalize": "Hospital admission",
    "y2_critical": "Critical outcome",
    "y3_ed_return_72h": "Return to the ED within 72 hours",
}


class TargetNames:
    """Names the target of a case, and the targets of a run."""

    @staticmethod
    def of_case(target: str | None, recorded: list[str]) -> list[str]:
        """The name of the case's own target, as the one item of a session's target names.

        ``recorded``, the names in the case's journey, answers for a case
        without a target; a label column without a name is shown as it is.
        """
        return [NAMES.get(target, target)] if target else recorded

    @staticmethod
    def of_run(targets: list[str | None], recorded: list[str]) -> str:
        """The names of the different targets of a run's cases, in the order of their label columns."""
        columns = sorted({target for target in targets if target})
        return ", ".join(NAMES.get(column, column) for column in columns) or ", ".join(recorded)
