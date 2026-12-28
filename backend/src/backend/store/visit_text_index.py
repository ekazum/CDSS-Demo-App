"""``VisitTextIndex`` — a full-text index of the visits, in memory, for the cdss-survey MCP's word search.

Each visit's presentation and test results are indexed under its
``row_id``, with SQLite's FTS5 and the Porter stemmer, so "fracture" also
finds "fractures". A search answers with ``row_id``s, which the caller only
counts or stores in the survey; no text leaves the index.
"""

import logging
import re
import sqlite3
import threading

logger = logging.getLogger(__name__)

# The index table, in an in-memory database.
INDEX_TABLE = "visit_text"


class VisitTextIndex:
    """Sole owner of the in-memory index and of its SQL."""

    def __init__(self, documents: dict[int, str]) -> None:
        """Index each visit's text under its ``row_id``."""
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute(f"CREATE VIRTUAL TABLE {INDEX_TABLE} USING fts5("
                             f"text, row_id UNINDEXED, tokenize='porter')")
            self._db.executemany(f"INSERT INTO {INDEX_TABLE} (text, row_id) VALUES (?, ?)",
                                 [(text, row_id) for row_id, text in documents.items()])
        logger.info("VisitTextIndex: %d visits indexed.", len(documents))

    def matching(self, phrases: list[str], every: bool) -> set[int]:
        """The visits whose text holds any of the phrases, or every one when ``every``.

        A phrase is its words in order. Raises ``ValueError`` when no phrase
        holds a word.
        """
        quoted = []
        for phrase in phrases:
            words = re.findall(r"\w+", phrase)
            if words:
                quoted.append('"' + " ".join(words) + '"')
        if not quoted:
            raise ValueError("give at least one word to look for")
        query = (" AND " if every else " OR ").join(quoted)
        with self._lock:
            return {int(row[0]) for row in self._db.execute(
                f"SELECT row_id FROM {INDEX_TABLE} WHERE {INDEX_TABLE} MATCH ?", (query,))}
