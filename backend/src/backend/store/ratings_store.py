"""``RatingsStore`` — owner of ``ratings.db``: the doctors, their lists, the ratings and the access tokens.

The backend process is the one writer of the file. A doctor is found by the
SHA-256 hash of the link token, and an access token by its hash the same way;
no token itself is ever stored. Each
doctor has a list of cases in an order of its own. A rating is
written as one ``ratings`` row and its ``scores`` rows in one transaction,
replacing the doctor's earlier rating of the case.
"""

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ai_runtime import SqliteStore

from backend.store.stored_doctor import StoredDoctor
from backend.store.stored_rating import StoredRating

logger = logging.getLogger(__name__)

# The tables of ratings.db, as ratings_schema.sql declares them.
DOCTORS_TABLE = "doctors"
LISTS_TABLE = "doctor_cases"
RATINGS_TABLE = "ratings"
SCORES_TABLE = "scores"
ACCESS_TABLE = "access_tokens"
UNDO_TABLE = "doctor_undo"
# The one list of every doctor, in a file made before each doctor had a list; read once, and left as it is.
OLD_SURVEY_TABLE = "survey_cases"
# ``user_version`` of a file whose doctors have lists.
LISTS_VERSION = 1


class RatingsStore(SqliteStore):
    """Sole owner of ``ratings.db``."""

    FILENAME = "ratings.db"
    SCHEMA_PATH = Path(__file__).with_name("ratings_schema.sql")

    def __init__(self, ratings_dir: Path) -> None:
        """Open (creating if absent) the store under ``ratings_dir``."""
        super().__init__(ratings_dir)
        self._carry_over_survey()

    def _carry_over_survey(self) -> None:
        """Once, give each case of an earlier file's one survey to the doctor who rated it first; the rest are free."""
        with self._lock, self._connect() as db:
            if int(db.execute("PRAGMA user_version").fetchone()[0]) >= LISTS_VERSION:
                return
            lists: dict[int, list[int]] = {}
            if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                          (OLD_SURVEY_TABLE,)).fetchone():
                for (row_id,) in db.execute(f"SELECT row_id FROM {OLD_SURVEY_TABLE} ORDER BY position").fetchall():
                    rater = db.execute(f"SELECT doctor_id FROM {RATINGS_TABLE} WHERE row_id = ? "
                                       f"ORDER BY submitted_at LIMIT 1", (row_id,)).fetchone()
                    if rater is not None:
                        lists.setdefault(int(rater[0]), []).append(int(row_id))
            for doctor_id, row_ids in lists.items():
                self._write_list(db, doctor_id, row_ids)
            db.execute(f"PRAGMA user_version = {LISTS_VERSION}")
        logger.info("RatingsStore: the earlier survey carried over to %d doctors.", len(lists))

    def add_doctor(self, name: str, token_hash: str) -> int:
        """Record a doctor with the hash of a new link token; return the ``doctor_id``.

        Raises ``ValueError`` for a ``token_hash`` already recorded.
        """
        created_at = self._now()
        try:
            with self._lock, self._connect() as db:
                cursor = db.execute(
                    f"INSERT INTO {DOCTORS_TABLE} (name, token_hash, created_at) "
                    f"VALUES (?, ?, ?)", (name, token_hash, created_at))
        except sqlite3.IntegrityError as error:
            raise ValueError("this link token is already recorded") from error
        assert cursor.lastrowid is not None  # type narrowing — not a runtime guard
        logger.info("RatingsStore: doctor %d added.", cursor.lastrowid)
        return cursor.lastrowid

    def doctor_id(self, token_hash: str) -> int | None:
        """The doctor whose valid link has this token hash.

        ``None`` for an unknown hash and for a revoked link.
        """
        with self._connect() as db:
            found = db.execute(
                f"SELECT doctor_id FROM {DOCTORS_TABLE} "
                f"WHERE token_hash = ? AND revoked_at IS NULL", (token_hash,)).fetchone()
        return None if found is None else int(found[0])

    def doctor_name(self, doctor_id: int) -> str | None:
        """The name of a doctor; ``None`` for an unknown ``doctor_id``."""
        with self._connect() as db:
            found = db.execute(
                f"SELECT name FROM {DOCTORS_TABLE} WHERE doctor_id = ?",
                (doctor_id,)).fetchone()
        return None if found is None else str(found[0])

    def doctors(self) -> list[StoredDoctor]:
        """Every doctor, in ``doctor_id`` order."""
        with self._connect() as db:
            rows = db.execute(
                f"SELECT doctor_id, name, created_at, revoked_at FROM {DOCTORS_TABLE} "
                f"ORDER BY doctor_id").fetchall()
        return [StoredDoctor(doctor_id=int(row[0]), name=str(row[1]),
                             created_at=str(row[2]), revoked_at=row[3])
                for row in rows]

    def replace_link(self, doctor_id: int, token_hash: str) -> bool:
        """Give a doctor a new link: its hash stored, the link valid again.

        Returns whether the doctor exists. Raises ``ValueError`` for a
        ``token_hash`` already recorded.
        """
        try:
            with self._lock, self._connect() as db:
                cursor = db.execute(
                    f"UPDATE {DOCTORS_TABLE} SET token_hash = ?, revoked_at = NULL "
                    f"WHERE doctor_id = ?", (token_hash, doctor_id))
        except sqlite3.IntegrityError as error:
            raise ValueError("this link token is already recorded") from error
        return cursor.rowcount == 1

    def revoke(self, doctor_id: int) -> bool:
        """End a doctor's link; a revoked link keeps its first time.

        Returns whether the doctor exists.
        """
        with self._lock, self._connect() as db:
            db.execute(
                f"UPDATE {DOCTORS_TABLE} SET revoked_at = ? "
                f"WHERE doctor_id = ? AND revoked_at IS NULL", (self._now(), doctor_id))
            found = db.execute(
                f"SELECT 1 FROM {DOCTORS_TABLE} WHERE doctor_id = ?",
                (doctor_id,)).fetchone()
        return found is not None

    def rename_doctor(self, doctor_id: int, name: str) -> bool:
        """Give a doctor another name; the link, the list and the ratings stay.

        Returns whether the doctor exists.
        """
        with self._lock, self._connect() as db:
            cursor = db.execute(f"UPDATE {DOCTORS_TABLE} SET name = ? WHERE doctor_id = ?", (name, doctor_id))
        return cursor.rowcount == 1

    def delete_doctor(self, doctor_id: int) -> bool:
        """Remove a doctor who has rated nothing, with the link and the list, in one transaction.

        Returns whether the doctor was removed: ``False`` for an unknown
        doctor and for one with a rating; nothing changes then.
        """
        with self._lock, self._connect() as db:
            cursor = db.execute(
                f"DELETE FROM {DOCTORS_TABLE} WHERE doctor_id = ? "
                f"AND NOT EXISTS (SELECT 1 FROM {RATINGS_TABLE} WHERE doctor_id = ?)", (doctor_id, doctor_id))
            if cursor.rowcount != 1:
                return False
            db.execute(f"DELETE FROM {LISTS_TABLE} WHERE doctor_id = ?", (doctor_id,))
            db.execute(f"DELETE FROM {UNDO_TABLE} WHERE doctor_id = ?", (doctor_id,))
        logger.info("RatingsStore: doctor %d deleted.", doctor_id)
        return True

    def lists(self) -> dict[int, list[int]]:
        """The cases of each doctor who has any, in the doctor's order, by ``doctor_id``."""
        lists: dict[int, list[int]] = {}
        with self._connect() as db:
            for doctor_id, row_id in db.execute(
                    f"SELECT doctor_id, row_id FROM {LISTS_TABLE} ORDER BY doctor_id, position"):
                lists.setdefault(int(doctor_id), []).append(int(row_id))
        return lists

    def doctor_list(self, doctor_id: int) -> list[int]:
        """The doctor's cases, in the doctor's order."""
        return self.lists().get(doctor_id, [])

    def save_list(self, doctor_id: int, row_ids: list[int], undoable: bool) -> None:
        """Make these cases the doctor's list, in this order, in one transaction.

        ``undoable`` keeps the earlier list for one undo. Ratings of cases
        left out stay stored. Raises ``ValueError`` for a ``row_id`` listed
        twice or in another doctor's list.
        """
        try:
            with self._lock, self._connect() as db:
                if undoable:
                    before = [int(row[0]) for row in db.execute(
                        f"SELECT row_id FROM {LISTS_TABLE} WHERE doctor_id = ? ORDER BY position", (doctor_id,))]
                    db.execute(f"INSERT OR REPLACE INTO {UNDO_TABLE} (doctor_id, row_ids) VALUES (?, ?)",
                               (doctor_id, json.dumps(before)))
                self._write_list(db, doctor_id, row_ids)
        except sqlite3.IntegrityError as error:
            raise ValueError("a case is listed twice, or is in another doctor's list") from error
        logger.info("RatingsStore: list of %d cases for doctor %d.", len(row_ids), doctor_id)

    def kept_list(self, doctor_id: int) -> list[int] | None:
        """The doctor's list kept for an undo; ``None`` when none is."""
        with self._connect() as db:
            found = db.execute(f"SELECT row_ids FROM {UNDO_TABLE} WHERE doctor_id = ?", (doctor_id,)).fetchone()
        return None if found is None else [int(row_id) for row_id in json.loads(found[0])]

    def restore_list(self, doctor_id: int) -> None:
        """Put back the doctor's kept list, once. Raises ``ValueError`` when none is kept."""
        kept = self.kept_list(doctor_id)
        if kept is None:
            raise ValueError(f"no list of doctor {doctor_id} is kept")
        with self._lock, self._connect() as db:
            self._write_list(db, doctor_id, kept)
            db.execute(f"DELETE FROM {UNDO_TABLE} WHERE doctor_id = ?", (doctor_id,))
        logger.info("RatingsStore: list of %d cases put back for doctor %d.", len(kept), doctor_id)

    @staticmethod
    def _write_list(db: sqlite3.Connection, doctor_id: int, row_ids: list[int]) -> None:
        """Replace the doctor's rows with these cases, numbered from 1, within the caller's transaction."""
        db.execute(f"DELETE FROM {LISTS_TABLE} WHERE doctor_id = ?", (doctor_id,))
        db.executemany(
            f"INSERT INTO {LISTS_TABLE} (row_id, doctor_id, position) VALUES (?, ?, ?)",
            [(row_id, doctor_id, position) for position, row_id in enumerate(row_ids, start=1)])

    def save_rating(self, doctor_id: int, row_id: int, scores: dict[str, int],
                    review: str | None, submitted_at: str) -> None:
        """Store a rating and its scores in one transaction, replacing an earlier one."""
        with self._lock, self._connect() as db:
            db.execute(
                f"INSERT OR REPLACE INTO {RATINGS_TABLE} "
                f"(doctor_id, row_id, review, submitted_at) VALUES (?, ?, ?, ?)",
                (doctor_id, row_id, review, submitted_at))
            db.execute(f"DELETE FROM {SCORES_TABLE} WHERE doctor_id = ? AND row_id = ?",
                       (doctor_id, row_id))
            db.executemany(
                f"INSERT INTO {SCORES_TABLE} (doctor_id, row_id, question, score) "
                f"VALUES (?, ?, ?, ?)",
                [(doctor_id, row_id, question, score) for question, score in scores.items()])

    def rating(self, doctor_id: int, row_id: int) -> StoredRating | None:
        """The doctor's rating of the case; ``None`` before the first submission."""
        with self._connect() as db:
            found = db.execute(
                f"SELECT review, submitted_at FROM {RATINGS_TABLE} "
                f"WHERE doctor_id = ? AND row_id = ?", (doctor_id, row_id)).fetchone()
            if found is None:
                return None
            scores = {str(question): int(score) for question, score in db.execute(
                f"SELECT question, score FROM {SCORES_TABLE} "
                f"WHERE doctor_id = ? AND row_id = ?", (doctor_id, row_id))}
        return StoredRating(doctor_id=doctor_id, row_id=row_id, scores=scores,
                            review=found[0], submitted_at=str(found[1]))

    def rated(self, doctor_id: int) -> set[int]:
        """The cases the doctor has rated."""
        with self._connect() as db:
            return {int(row[0]) for row in db.execute(
                f"SELECT row_id FROM {RATINGS_TABLE} WHERE doctor_id = ?", (doctor_id,))}

    def ratings(self) -> list[StoredRating]:
        """Every rating with its scores, by doctor and case."""
        scores: dict[tuple[int, int], dict[str, int]] = {}
        with self._connect() as db:
            rows = db.execute(
                f"SELECT doctor_id, row_id, review, submitted_at FROM {RATINGS_TABLE} "
                f"ORDER BY doctor_id, row_id").fetchall()
            for doctor_id, row_id, question, score in db.execute(
                    f"SELECT doctor_id, row_id, question, score FROM {SCORES_TABLE}"):
                scores.setdefault((int(doctor_id), int(row_id)), {})[str(question)] = int(score)
        return [StoredRating(doctor_id=int(row[0]), row_id=int(row[1]),
                             scores=scores.get((int(row[0]), int(row[1])), {}),
                             review=row[2], submitted_at=str(row[3]))
                for row in rows]

    def set_access(self, kind: str, token_hash: str) -> str:
        """Record the hash of a new access token of ``kind``, ending the earlier one.

        Returns the time it was made. Raises ``ValueError`` for a
        ``token_hash`` already recorded.
        """
        created_at = self._now()
        try:
            with self._lock, self._connect() as db:
                db.execute(
                    f"INSERT OR REPLACE INTO {ACCESS_TABLE} (kind, token_hash, created_at) "
                    f"VALUES (?, ?, ?)", (kind, token_hash, created_at))
        except sqlite3.IntegrityError as error:
            raise ValueError("this access token is already recorded") from error
        logger.info("RatingsStore: a new %s token.", kind)
        return created_at

    def access_kind(self, token_hash: str) -> str | None:
        """The kind of the valid access token with this hash; ``None`` for an unknown hash."""
        with self._connect() as db:
            found = db.execute(
                f"SELECT kind FROM {ACCESS_TABLE} WHERE token_hash = ?",
                (token_hash,)).fetchone()
        return None if found is None else str(found[0])

    def access(self) -> dict[str, str]:
        """When the valid token of each kind was made, by kind."""
        with self._connect() as db:
            return {str(kind): str(created_at) for kind, created_at in db.execute(
                f"SELECT kind, created_at FROM {ACCESS_TABLE}")}

    @staticmethod
    def _now() -> str:
        """The current UTC time, ISO 8601, to the second."""
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
