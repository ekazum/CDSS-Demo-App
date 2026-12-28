"""``CdssDataFile`` — the checks a ``cdss-data.db`` from elsewhere passes before it is opened as the store.

``CdssDataStore`` creates its tables when they are absent, so a file is
checked as it arrived: a SQLite file, undamaged, holding the four tables and
every key of the run identity, at least one case, and no trigger or view,
which would run code of the file's author when the tables are read or written.
"""

import logging
import sqlite3
from pathlib import Path

from cdss_data.cdss_data_store import (CASES_TABLE, EPISODES_TABLE, JUDGED_TABLE, META_KEYS,
                                       META_TABLE)

logger = logging.getLogger(__name__)

# The first bytes of every SQLite database file.
SQLITE_HEADER = b"SQLite format 3\x00"
# The tables a complete file holds.
REQUIRED_TABLES = (META_TABLE, CASES_TABLE, EPISODES_TABLE, JUDGED_TABLE)
# Kinds of schema object that hold code.
CODE_OBJECTS = ("trigger", "view")
# The answer of a quick check on an undamaged file.
QUICK_CHECK_OK = "ok"


class CdssDataFile:
    """Checks one file before it is used as CDSS-data."""

    @staticmethod
    def problems(path: Path) -> list[str]:
        """What keeps the file at ``path`` from serving as CDSS-data; empty when nothing does.

        The file is read, never written. A problem names no case, so it can be
        shown wherever the upload was started.
        """
        with path.open("rb") as file:
            if file.read(len(SQLITE_HEADER)) != SQLITE_HEADER:
                return ["the file is not a SQLite database"]
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
            db.setconfig(sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False)
            return CdssDataFile._read_problems(db)
        except sqlite3.DatabaseError as error:
            logger.warning("CdssDataFile: %s could not be read: %s", path.name, error)
            return ["the file is a damaged SQLite database"]
        finally:
            db.close()

    @staticmethod
    def _read_problems(db: sqlite3.Connection) -> list[str]:
        """The problems of an open file, each check after the ones it depends on."""
        if db.execute("PRAGMA quick_check").fetchone() != (QUICK_CHECK_OK,):
            return ["the file is a damaged SQLite database"]
        objects = db.execute("SELECT type, name FROM sqlite_master").fetchall()
        if any(kind in CODE_OBJECTS for kind, _ in objects):
            return ["the file holds triggers or views"]
        tables = {name for kind, name in objects if kind == "table"}
        missing = [table for table in REQUIRED_TABLES if table not in tables]
        if missing:
            return [f"the file lacks the tables {', '.join(missing)}"]
        problems: list[str] = []
        keys = {str(row[0]) for row in db.execute(f"SELECT key FROM {META_TABLE}")}
        absent = [key for key in META_KEYS if key not in keys]
        if absent:
            problems.append(f"the run identity lacks {', '.join(absent)}")
        if db.execute(f"SELECT count(*) FROM {CASES_TABLE}").fetchone()[0] == 0:
            problems.append("the file holds no case")
        return problems
