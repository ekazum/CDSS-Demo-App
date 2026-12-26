"""``RatingsStore`` — owner of ``ratings.db``: the doctors, the survey, the ratings and the access tokens.

The backend process is the one writer of the file. A doctor is found by the
SHA-256 hash of the link token, and an access token by its hash the same way;
no token itself is ever stored. The survey
is one list of cases in one order, the same for every doctor. A rating is
written as one ``ratings`` row and its ``scores`` rows in one transaction,
replacing the doctor's earlier rating of the case.
"""

import json
import logging
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ai_runtime import SqliteStore

from backend.store.stored_doctor import StoredDoctor
from backend.store.stored_rating import StoredRating

logger = logging.getLogger(__name__)

# The tables of ratings.db, as ratings_schema.sql declares them.
DOCTORS_TABLE = "doctors"
SURVEY_TABLE = "survey_cases"
RATINGS_TABLE = "ratings"
SCORES_TABLE = "scores"
ACCESS_TABLE = "access_tokens"
UNDO_TABLE = "survey_undo"


class RatingsStore(SqliteStore):
    """Sole owner of ``ratings.db``."""

    FILENAME = "ratings.db"
    SCHEMA_PATH = Path(__file__).with_name("ratings_schema.sql")

    def __init__(self, ratings_dir: Path) -> None:
        """Open (creating if absent) the store under ``ratings_dir``."""
        super().__init__(ratings_dir)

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

    def set_survey(self, row_ids: list[int]) -> None:
        """Make these cases the survey, in this order, replacing the earlier list.

        Ratings of cases left out stay stored. Raises ``ValueError`` for a
        ``row_id`` listed twice.
        """
        self._check_once(row_ids)
        with self._lock, self._connect() as db:
            self._write_survey(db, row_ids)
        logger.info("RatingsStore: survey of %d cases.", len(row_ids))

    def choose_survey(self, row_ids: list[int]) -> None:
        """Make these cases the survey, keeping the earlier list for one undo, in one transaction.

        Raises ``ValueError`` for a ``row_id`` listed twice.
        """
        self._check_once(row_ids)
        with self._lock, self._connect() as db:
            before = [int(row[0]) for row in db.execute(
                f"SELECT row_id FROM {SURVEY_TABLE} ORDER BY position")]
            db.execute(f"INSERT OR REPLACE INTO {UNDO_TABLE} (slot, row_ids) VALUES (1, ?)",
                       (json.dumps(before),))
            self._write_survey(db, row_ids)
        logger.info("RatingsStore: survey of %d cases chosen; the earlier %d kept for undo.",
                    len(row_ids), len(before))

    def undo_survey(self) -> list[int] | None:
        """Put back the survey kept by the last ``choose_survey``, once; return it.

        ``None`` when no list is kept.
        """
        with self._lock, self._connect() as db:
            found = db.execute(f"SELECT row_ids FROM {UNDO_TABLE} WHERE slot = 1").fetchone()
            if found is None:
                return None
            row_ids = [int(row_id) for row_id in json.loads(found[0])]
            self._write_survey(db, row_ids)
            db.execute(f"DELETE FROM {UNDO_TABLE}")
        logger.info("RatingsStore: survey of %d cases put back.", len(row_ids))
        return row_ids

    @staticmethod
    def _check_once(row_ids: list[int]) -> None:
        """Raise ``ValueError`` for a ``row_id`` listed twice."""
        repeated = sorted(row_id for row_id, count in Counter(row_ids).items() if count > 1)
        if repeated:
            raise ValueError(f"cases listed twice: {repeated}")

    @staticmethod
    def _write_survey(db: sqlite3.Connection, row_ids: list[int]) -> None:
        """Replace the survey's rows with these cases, numbered from 1, within the caller's transaction."""
        db.execute(f"DELETE FROM {SURVEY_TABLE}")
        db.executemany(
            f"INSERT INTO {SURVEY_TABLE} (row_id, position) VALUES (?, ?)",
            [(row_id, position) for position, row_id in enumerate(row_ids, start=1)])

    def survey(self) -> list[int]:
        """The survey's cases, in ``position`` order."""
        with self._connect() as db:
            return [int(row[0]) for row in db.execute(
                f"SELECT row_id FROM {SURVEY_TABLE} ORDER BY position")]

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
