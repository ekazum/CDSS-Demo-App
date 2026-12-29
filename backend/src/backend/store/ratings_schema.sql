-- ratings.db: the tables RatingsStore declares.
--
-- The backend is the one writer of this file. A rating is one ratings row and
-- one scores row per question, written together.

-- One row per doctor and personal link; the token itself is never stored.
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id  INTEGER PRIMARY KEY,
    name       TEXT    NOT NULL,         -- name the administrator gave the doctor
    token_hash TEXT    NOT NULL UNIQUE,  -- SHA-256 of the link token, hex
    created_at TEXT    NOT NULL,         -- UTC, ISO 8601
    revoked_at TEXT                      -- NULL while the link is valid
);

-- The cases of each doctor, in the doctor's own order. A case is in one list at most.
CREATE TABLE IF NOT EXISTS doctor_cases (
    row_id    INTEGER PRIMARY KEY,       -- CDSS key of the case
    doctor_id INTEGER NOT NULL,
    position  INTEGER NOT NULL,          -- 1, 2, ... in the doctor's list
    UNIQUE (doctor_id, position)
);

-- One row per doctor and rated case; submitting again replaces it.
CREATE TABLE IF NOT EXISTS ratings (
    doctor_id    INTEGER NOT NULL,
    row_id       INTEGER NOT NULL,
    review       TEXT,                   -- free text; NULL when none was written
    submitted_at TEXT    NOT NULL,       -- UTC, ISO 8601
    PRIMARY KEY (doctor_id, row_id)
);

-- One row per rated case and question.
CREATE TABLE IF NOT EXISTS scores (
    doctor_id INTEGER NOT NULL,
    row_id    INTEGER NOT NULL,
    question  TEXT    NOT NULL,          -- order | faithful | clinical
    score     INTEGER NOT NULL CHECK (score BETWEEN 1 AND 10),
    PRIMARY KEY (doctor_id, row_id, question)
) WITHOUT ROWID;

-- One row per kind of access token: upload, claude. The token itself is never stored;
-- a new token of a kind replaces the row, which ends the earlier token.
CREATE TABLE IF NOT EXISTS access_tokens (
    kind       TEXT PRIMARY KEY,         -- upload | claude
    token_hash TEXT NOT NULL UNIQUE,     -- SHA-256 of the token, hex
    created_at TEXT NOT NULL             -- UTC, ISO 8601
);

-- A doctor's list as it was before Claude's last choice, for one undo: a JSON list of row_ids.
CREATE TABLE IF NOT EXISTS doctor_undo (
    doctor_id INTEGER PRIMARY KEY,
    row_ids   TEXT NOT NULL
);
