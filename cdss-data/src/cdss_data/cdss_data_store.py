"""``CdssDataStore`` — owner of the demo's side of ``cdss-data.db``.

CDSS-data is the explanation store of one CDSS run with two tables beside
it. CDSS's ``ExplanationStore`` writes ``episodes`` and ``judged``; this
store adds ``meta``, the identity of the run the file was built from, and
``cases``, one row per ED visit with what the survey lists and filters on.
Every table is keyed by ``row_id``, the CDSS key of an ED visit.

The data-builder writes through it in the lab. The backend and the analysis
read through it, the backend from a read-only mount.
"""

import json
import logging
from pathlib import Path
from typing import Any

from ai_runtime import SqliteStore

logger = logging.getLogger(__name__)

# The tables of cdss-data.db: the first two are this store's, the last two
# are written by CDSS's ExplanationStore and only read here.
META_TABLE = "meta"
CASES_TABLE = "cases"
EPISODES_TABLE = "episodes"
JUDGED_TABLE = "judged"

# The identity of the run a file was built from; every key is required.
META_KEYS = ("run_id", "run_label", "cdss_commit", "target",
             "explainer_model", "judge_model")

# The columns of the cases table, as cdss_data_schema.sql declares them.
CASE_COLUMNS = ("row_id", "target", "kind", "control_type", "label", "age",
                "gender", "panels_recorded", "step_count")

# The columns of the episodes table that CDSS stores as JSON.
EPISODE_JSON_COLUMNS = ("snapshot", "withheld_reasons")

# The arms of judged that hold the judge's score of a case; every other arm is
# a control. ``matched`` scores an explanation against its own journey, and
# ``trace`` scores the tests of the journey alone, on the order axis.
MATCHED_ARM = "matched"
TRACE_ARM = "trace"
SCORE_ARMS = (MATCHED_ARM, TRACE_ARM)


class CdssDataStore(SqliteStore):
    """Sole owner of the ``meta`` and ``cases`` tables; reader of the rest."""

    FILENAME = "cdss-data.db"
    SCHEMA_PATH = Path(__file__).with_name("cdss_data_schema.sql")

    def __init__(self, data_dir: Path) -> None:
        """Open (creating if absent) the store under ``data_dir``."""
        super().__init__(data_dir)

    def write_meta(self, meta: dict[str, str]) -> None:
        """Record the identity of the run this file was built from.

        ``meta`` holds exactly the ``META_KEYS``; raises ``ValueError``
        naming the missing and the unexpected keys otherwise.
        """
        missing = sorted(set(META_KEYS) - set(meta))
        unexpected = sorted(set(meta) - set(META_KEYS))
        if missing or unexpected:
            raise ValueError(
                f"meta keys: missing {missing}, unexpected {unexpected}")
        self.set_pairs(META_TABLE, meta)

    def meta(self) -> dict[str, str]:
        """The identity of the run this file was built from."""
        return {key: str(value)
                for key, value in self.read_pairs(META_TABLE).items()}

    def add_cases(self, rows: list[dict[str, Any]]) -> None:
        """Record one row per ED visit, in the columns of the ``cases`` table.

        A row replaces the stored row of the same ``row_id``. Raises
        ``ValueError`` for a row whose keys differ from ``CASE_COLUMNS``,
        because ``append`` would add a column for an unknown key.
        """
        for row in rows:
            if set(row) != set(CASE_COLUMNS):
                raise ValueError(
                    f"case row {row.get('row_id')}: columns {sorted(row)}, "
                    f"expected {sorted(CASE_COLUMNS)}")
        self.append(CASES_TABLE, rows, key="row_id")

    def cases(self) -> list[dict[str, Any]]:
        """Every case row, in ``row_id`` order."""
        return self.read(CASES_TABLE, order_by="row_id")

    def episode(self, row_id: int) -> dict[str, Any] | None:
        """One recorded journey as CDSS stored it, its JSON columns decoded.

        ``None`` when the file holds no such ED visit.
        """
        with self._connect() as db:
            cursor = db.execute(
                f"SELECT * FROM {EPISODES_TABLE} WHERE row_id = ?", (row_id,))
            found = cursor.fetchone()
            names = [column[0] for column in cursor.description]
        if found is None:
            return None
        row = dict(zip(names, found))
        for column in EPISODE_JSON_COLUMNS:
            if row.get(column) is not None:
                row[column] = json.loads(row[column])
        return row

    def target_names(self) -> list[str]:
        """The display name of each target, as the recorded snapshots carry them.

        An empty list for a file without episodes.
        """
        with self._connect() as db:
            found = db.execute(
                f"SELECT snapshot FROM {EPISODES_TABLE} ORDER BY row_id LIMIT 1").fetchone()
        if found is None:
            return []
        return [str(name) for name in json.loads(found[0])["target_names"]]

    def judged(self) -> list[dict[str, Any]]:
        """The judge's scores of every case, as CDSS recorded them."""
        return self.read(JUDGED_TABLE, order_by="row_id, axis, arm")

    def judge_scores(self) -> dict[int, dict[str, float | None]]:
        """The judge's score of each case on every axis.

        Returns ``{row_id: {axis: score}}`` from the rows of ``SCORE_ARMS``:
        an explanation against its own journey, and the tests of the journey
        alone on the order axis. ``None`` is the score of a judgment that
        named no score.
        """
        scores: dict[int, dict[str, float | None]] = {}
        for row in self.judged():
            if row["arm"] in SCORE_ARMS:
                scores.setdefault(int(row["row_id"]), {})[row["axis"]] = row["score"]
        return scores

    def unexplained(self, row_ids: list[int]) -> list[int]:
        """The cases among ``row_ids`` without an explanation or a judge score on every axis.

        The axes are the ones the judge scored in this file, so a file the
        judge scored on none returns every case. Returned in ``row_id`` order.
        """
        scores = self.judge_scores()
        axes = {axis for by_axis in scores.values() for axis in by_axis}
        failed: list[int] = []
        for row_id in row_ids:
            episode = self.episode(row_id)
            explained = episode is not None and bool(episode["account"])
            judged = bool(axes) and set(scores.get(row_id, {})) == axes
            if not (explained and judged):
                failed.append(row_id)
        return sorted(failed)
