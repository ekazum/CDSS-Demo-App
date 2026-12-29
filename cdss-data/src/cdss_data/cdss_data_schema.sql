-- cdss-data.db: the table CdssDataStore declares.
--
-- The file holds four tables. CDSS's ExplanationStore owns episodes and
-- judged. CdssDataStore owns meta, a key/value table created on its first
-- write, and cases, declared here.

-- One row per recorded ED visit: what the survey lists and filters on.
CREATE TABLE IF NOT EXISTS cases (
    row_id          INTEGER PRIMARY KEY,  -- CDSS key of the ED visit
    target          TEXT    NOT NULL,     -- label column of the case's target
    kind            TEXT    NOT NULL,     -- agent: the agent's journey | real: the visit's own | control
    control_type    TEXT,                 -- other_tests: another patient's tests | reversed; NULL for no control
    label           INTEGER NOT NULL,     -- true value of that target: 0 | 1
    age             INTEGER NOT NULL,
    gender          TEXT    NOT NULL,     -- F | M
    panels_recorded INTEGER NOT NULL,     -- test panels of the visit that hold data
    step_count      INTEGER NOT NULL      -- decisions of the recorded journey
);
