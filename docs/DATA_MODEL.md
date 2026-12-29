# CDSS-Demo-App Data Model

## Table of Contents

1. [cdss-data.db](#1-cdss-datadb)
2. [ratings.db](#2-ratingsdb)
3. [Relations](#3-relations)

---

## 1. cdss-data.db

One file per stored CDSS run. The VM keeps every run it received as `runs/<run_id>.db` in its CDSS-data folder, and
a copy of the active one as `cdss-data.db`; an upload is checked in `incoming/` and leaves nothing there.

| Table      | Declared by             | Holds                                                      |
|------------|-------------------------|------------------------------------------------------------|
| `meta`     | `CdssDataStore`         | The identity of the run the file was built from            |
| `cases`    | `CdssDataStore`         | One row per ED visit: what the survey lists and filters on |
| `episodes` | CDSS `ExplanationStore` | One row per ED visit: the journey and its explanation      |
| `judged`   | CDSS `ExplanationStore` | The judge's scores of the explanations                     |

### meta

A key/value table: `key` TEXT is the primary key, a text value is held in `text` TEXT and a numeric value in
`value` REAL. Every key below holds text.

| Key               | Meaning                                                             |
|-------------------|---------------------------------------------------------------------|
| `run_id`          | Id of the stored CDSS run                                           |
| `run_label`       | Label of the stored CDSS run                                        |
| `cdss_commit`     | CDSS commit the file was built on                                   |
| `target`          | Label column the run's agent predicts, for example `y1_hospitalize` |
| `explainer_model` | Model that wrote the explanations                                   |
| `judge_model`     | Model that scored the explanations                                  |

### cases

Primary key: `row_id`.

| Column            | Type    | Meaning                                          |
|-------------------|---------|--------------------------------------------------|
| `row_id`          | INTEGER | CDSS key of the ED visit                         |
| `label`           | INTEGER | True value of the run's target: 0 or 1           |
| `age`             | INTEGER | Age at the visit                                 |
| `gender`          | TEXT    | `F` or `M`                                       |
| `panels_recorded` | INTEGER | Number of the visit's test panels that hold data |
| `step_count`      | INTEGER | Number of decisions in the recorded journey      |

### episodes

Primary key: `row_id`.

| Column              | Type       | Meaning                                                                          |
|---------------------|------------|----------------------------------------------------------------------------------|
| `row_id`            | INTEGER    | CDSS key of the ED visit                                                         |
| `snapshot`          | TEXT, JSON | The journey: the visit record, the steps with result and predicted risk, the end |
| `captions`          | TEXT       | The same journey as the text the explainer and the judge read                    |
| `account`           | TEXT       | The explanation; NULL when the CDSS verifier withheld it                         |
| `withheld_reasons`  | TEXT, JSON | The verifier's reasons; NULL when the explanation stands                         |
| `termination_cause` | TEXT       | How the episode ended                                                            |
| `regime`            | TEXT       | Moment explained: `mid` or `final`. CDSS-data holds `final`                      |
| `asked_at`          | INTEGER    | Number of decisions the explanation covers                                       |

The fields of `snapshot` are the session view and the step dict of the CDSS inference module, defined in section 2
of its `INFERENCE_DETAILED_DESIGN.md`.

### judged

Primary key: (`row_id`, `axis`, `arm`).

| Column           | Type    | Meaning                                                            |
|------------------|---------|--------------------------------------------------------------------|
| `row_id`         | INTEGER | ED visit whose journey was scored                                  |
| `axis`           | TEXT    | `faithful`, `clinical` or `order`                                  |
| `arm`            | TEXT    | What was scored on the axis; the arms are listed under the table   |
| `account_row_id` | INTEGER | ED visit whose explanation was scored; the visit itself on `order` |
| `score`          | REAL    | 0 to 10, or 1 to 10 on `order`; NULL when the judge named no score |

The arms of `faithful` and `clinical` score an explanation against this journey: `matched` is the visit's own
explanation, `mismatched` the explanation of another visit, and `wrong_diagnoses`, on `clinical` only, the visit's own
explanation with its diagnoses replaced. The arms of `order` score the tests of the journey alone: `trace` in the
agent's order, `real` in the order of the real visit, and `reversed` in reverse. `matched` and `trace` are the judge's
scores of the case; the other arms are the judge's controls.

---

## 2. ratings.db

One file per deployment.

| Table           | Holds                                  |
|-----------------|----------------------------------------|
| `doctors`       | One row per doctor and personal link   |
| `doctor_cases`  | The cases of each doctor, in order     |
| `ratings`       | One row per doctor and rated case      |
| `scores`        | One row per rated case and question    |
| `access_tokens` | One row per kind of access token       |
| `doctor_undo`   | A list before Claude's last choice     |

### doctors

Primary key: `doctor_id`.

| Column       | Type         | Meaning                                                 |
|--------------|--------------|---------------------------------------------------------|
| `doctor_id`  | INTEGER      | Id of the doctor                                        |
| `name`       | TEXT         | Name the administrator gave the doctor                  |
| `token_hash` | TEXT, unique | Hash of the token in the doctor's personal link         |
| `created_at` | TEXT         | Creation time, UTC, ISO 8601                            |
| `revoked_at` | TEXT         | Time the link was revoked; NULL while the link is valid |

### doctor_cases

Primary key: `row_id`, so a case is in one list at most. Unique: (`doctor_id`, `position`).

| Column      | Type    | Meaning                                 |
|-------------|---------|-----------------------------------------|
| `row_id`    | INTEGER | CDSS key of the case                    |
| `doctor_id` | INTEGER | The doctor whose list holds the case    |
| `position`  | INTEGER | Place of the case in the doctor's order |

A file made before each doctor had a list also holds `survey_cases` and `survey_undo`, which are read once and kept.

### ratings

Primary key: (`doctor_id`, `row_id`). Submitting a case again replaces its row.

| Column         | Type    | Meaning                        |
|----------------|---------|--------------------------------|
| `doctor_id`    | INTEGER | The rating doctor              |
| `row_id`       | INTEGER | The rated ED visit             |
| `review`       | TEXT    | Free-text review               |
| `submitted_at` | TEXT    | Submission time, UTC, ISO 8601 |

### scores

Primary key: (`doctor_id`, `row_id`, `question`).

| Column      | Type    | Meaning                                           |
|-------------|---------|---------------------------------------------------|
| `doctor_id` | INTEGER | The rating doctor                                 |
| `row_id`    | INTEGER | The rated ED visit                                |
| `question`  | TEXT    | `order`, `faithful` or `clinical`                 |
| `score`     | INTEGER | 1 to 10                                           |

### access_tokens

Primary key: `kind`. A new token of a kind replaces the row, which ends the earlier token.

| Column       | Type         | Meaning                             |
|--------------|--------------|-------------------------------------|
| `kind`       | TEXT         | `upload` or `claude`                |
| `token_hash` | TEXT, unique | Hash of the token, SHA-256 in hex   |
| `created_at` | TEXT         | Time it was made, UTC, ISO 8601     |

---

## 3. Relations

- **`row_id`** is the CDSS key of an ED visit. It joins `cases`, `episodes` and `judged` inside `cdss-data.db`, and
  joins `doctor_cases`, `ratings` and `scores` to them across the two files.
- **`doctor_id`** joins `doctor_cases`, `ratings` and `scores` to `doctors`.
- **`ratings` and `scores`.** Each `ratings` row has one `scores` row per question.
- **`question` and `axis`.** The questions `order`, `faithful` and `clinical` carry the names of the judge's axes.
  A doctor's score pairs with the judge's score of the same `row_id` and axis: the `matched` score on `faithful`
  and `clinical`, and the `trace` score on `order`.
