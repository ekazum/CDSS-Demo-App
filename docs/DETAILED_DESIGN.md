# CDSS-Demo-App Detailed Design

This document describes how each module of CDSS-Demo-App works. The components, flows and deployment are in
`ARCHITECTURE.md`, the database tables in `DATA_MODEL.md`, and the configuration keys in `CONFIGURATION.md`.

## Table of Contents

1. [Module Decomposition](#1-module-decomposition)
2. [Cross-Cutting Concerns](#2-cross-cutting-concerns)
3. [Class Diagram](#3-class-diagram)
4. [cdss-data](#4-cdss-data)
   - [4.1 CdssDataStore](#41-cdssdatastore)
5. [data-builder](#5-data-builder)
   - [5.1 DataBuilder](#51-databuilder)
   - [5.2 CaseSelector](#52-caseselector)
   - [5.3 CdssAdapter](#53-cdssadapter)
   - [5.4 DataPublisher](#54-datapublisher)
   - [5.5 Entry Point](#55-entry-point)
6. [Backend](#6-backend)
   - [6.1 Application](#61-application)
   - [6.2 SessionReplayer](#62-sessionreplayer)
   - [6.3 SurveyService](#63-surveyservice)
   - [6.4 AdminService](#64-adminservice)
   - [6.5 RatingsStore](#65-ratingsstore)
   - [6.6 LinkAuthenticator](#66-linkauthenticator)
   - [6.7 HTTP API](#67-http-api)
7. [Frontend](#7-frontend)
   - [7.1 Structure](#71-structure)
   - [7.2 Classes](#72-classes)
   - [7.3 Screens](#73-screens)
   - [7.4 Client State](#74-client-state)
8. [Analysis](#8-analysis)
   - [8.1 RatingsAnalysis](#81-ratingsanalysis)
   - [8.2 RatingsLoader](#82-ratingsloader)
   - [8.3 AgreementMetrics](#83-agreementmetrics)
   - [8.4 ReportWriter](#84-reportwriter)
9. [Testing Hooks](#9-testing-hooks)
10. [Security](#10-security)

---

## 1. Module Decomposition

The structural rules every module follows.

### Orchestrator Pattern

Each Python component has one orchestrator class that owns its top-level pipeline and composes focused sub-classes,
one per concern. A sub-class does one thing and is called by its orchestrator only. The orchestrator takes each
sub-class as an optional constructor argument and builds the missing ones from its configuration, so a test passes a
fake. The orchestrator's method carries the name of the operation.

```python
class DataBuilder:
    def __init__(self, config: DataBuilderConfig, adapter: CdssAdapter | None = None,
                 selector: CaseSelector | None = None, publisher: DataPublisher | None = None) -> None:
        self._adapter = adapter or CdssAdapter(config)
        self._selector = selector or CaseSelector(config)
        self._publisher = publisher or DataPublisher(config)

    def build(self) -> Path: ...
```

### Component Boundaries

One package per component. A package imports the packages that section 4 of `ARCHITECTURE.md` lists for it. CDSS is
imported by `data_builder/cdss_adapter.py` alone. Components exchange files: `cdss-data.db` and the ratings CSV.

### File Naming

| Pattern                 | Holds                                            |
|-------------------------|--------------------------------------------------|
| `<class_name>.py`       | One class, the file named after it in snake case |
| `<component>_main.py`   | The entry point of the component                 |
| `<component>_config.py` | The typed configuration of the component         |
| `<name>_schema.sql`     | The schema a store runs on open                  |
| `<area>_api.py`         | The routes of one API area                       |
| `<Name>Page.tsx`        | One frontend screen with its route               |
| `<class-name>.ts`       | One frontend class, the file in kebab case       |
| `test_<module>.py`      | The tests of one module                          |

### Encapsulation

- The public interface of a class is its public methods; every helper carries the `_` prefix.
- Values passed between classes are frozen dataclasses. Rows exchanged with a store are dicts keyed by column name,
  as in the CDSS stores.
- A class receives its typed configuration in the constructor.
- A store class is the sole owner of the SQL of its tables.

---

## 2. Cross-Cutting Concerns

The concerns every module shares, defined once.

### Configuration

Each component has one configuration class on ai-runtime's `YamlConfig`, written as the CDSS configuration modules
are: `parse_args` is the module's only module-level function, validators check each key, the directories are offered
as `Path` properties, and `log_loaded` reports the load in one line. The entry point loads the class once with
`from_yaml` and passes it to the constructors, so an invalid key stops the job at startup. A key carries the prefix
of its component in upper case. The keys and their defaults are in `CONFIGURATION.md`. A secret comes from the
environment and stays out of the YAML file: `BackendConfig.admin_secret` reads `CDSS_DEMO_ADMIN_SECRET`.

---

### Logging

Logging is the CDSS one. Every module takes its logger at module level with `logging.getLogger(__name__)`. The
entry point calls ai-runtime's `setup_logging()` first, which sets the root logger to the shared format on stdout.
The backend runs uvicorn with `log_config=None`, so the server's lines pass through the same root logger, and holds
the request log at `WARNING`.

| Level     | Use                                              |
|-----------|--------------------------------------------------|
| `INFO`    | Start and end of each step, with counts          |
| `WARNING` | A recoverable event, such as a replaced case     |
| `ERROR`   | A failed request that leaves the process running |

A log line carries `row_id`, `doctor_id` and counts. Record text, explanations, reviews and link tokens stay out of
the logs.

---

### Shared Code

| Code            | From        | Used by                         |
|-----------------|-------------|---------------------------------|
| `CdssDataStore` | `cdss-data` | data-builder, backend, analysis |
| `SqliteStore`   | ai-runtime  | `CdssDataStore`, `RatingsStore` |
| `YamlConfig`    | ai-runtime  | Every configuration class       |
| `setup_logging` | ai-runtime  | Every entry point               |

---

## 3. Class Diagram

One diagram of every orchestrator and its sub-classes.

```text
cdss-data
CdssDataStore (SqliteStore)         write_meta(), add_cases(), meta(), cases(), episode(), target_names(), judged(),
                                    matched_scores()

data-builder
DataBuilder (orchestrator)          build()
├── CdssAdapter                     candidates(), explain(), episode_states(), judge(), run_identity()
├── CaseSelector                    rank()
└── DataPublisher                   publish()
Candidate (frozen dataclass)        one ED visit offered for selection
DataBuilderConfig (YamlConfig)      the typed configuration

backend
BackendApp (orchestrator)           create()
├── LinkAuthenticator               doctor_id(), check_admin()
├── SessionReplayer                 start(), view(), step(), row_id(), explain()
├── SurveyService                   survey(), cases(), check_open(), rating(), submit()
├── AdminService                    doctors(), add_doctor(), new_link(), revoke(), survey(), set_survey(),
│                                   ratings(), ratings_csv()
├── RatingsStore (SqliteStore)      add_doctor(), doctor_id(), doctor_name(), doctors(), replace_link(), revoke(),
│                                   set_survey(), survey(), save_rating(), rating(), rated(), ratings()
├── SessionApi                      router()
├── SurveyApi                       router()
└── AdminApi                        router()
LinkToken                           new(), hashed()
StoredDoctor (frozen dataclass)     one doctor and the state of the personal link
StoredRating (frozen dataclass)     one doctor's rating of one case
BackendConfig (YamlConfig)          the typed configuration

frontend
main.tsx                            the routes under /d/:token and under /admin
├── doctor/Frame                    what every doctor screen sits in
├── doctor/HomePage, PatientPage, JourneyPage, RatingPage       a screen with its loader and action
├── doctor/doctor-parts             TopLine, Presentation, StepCard, RiskValue, ScoreRow
├── doctor/ classes                 DemoApi, RatingCheck (FormCheck), RatingForm, RiskFormat, StepWords,
│                                   VisitOrder
├── admin/AdminFrame                what every admin screen sits in
├── admin/AdminSignInPage, AdminDoctorsPage, AdminSurveyPage, AdminRatingsPage     a screen with its loader
├── admin/admin-parts               Tile, ProgressBar, LinkState
├── admin/ classes                  AdminApi, AdminSession, AdminPaths, DoctorStats, SurveyOrder, CaseFilter,
│                                   RatingFilter, DoctorCheck (FormCheck), FileSave, DateFormat, ScoreFormat
├── parts                           Heading, and the button and box styles
└── shared classes                  ApiCall, DemoPaths, DemoTexts, FormCheck
```

---

## 4. cdss-data

The shared package that owns `cdss-data.db`.

### 4.1 CdssDataStore

`CdssDataStore(data_dir)` extends `SqliteStore` with the file name `cdss-data.db` and the schema
`cdss_data_schema.sql`, which declares `cases`. Opening runs the schema. On a published file every statement finds
its table, so the store opens a file mounted read-only.

| Method             | Caller                | Behaviour                                                              |
|--------------------|-----------------------|------------------------------------------------------------------------|
| `write_meta(meta)` | data-builder          | Checks that the keys equal `META_KEYS`, then `set_pairs("meta", meta)` |
| `meta()`           | backend, analysis     | `read_pairs("meta")`                                                   |
| `add_cases(rows)`  | data-builder          | `append("cases", rows, key="row_id")`                                  |
| `cases()`          | backend, analysis     | `read("cases", order_by="row_id")`                                     |
| `episode(row_id)`  | backend               | One row of `episodes`, with its JSON columns decoded                   |
| `target_names()`   | backend               | The `target_names` of a recorded snapshot: the name of each target     |
| `judged()`         | analysis              | `read("judged", order_by="row_id, axis, arm")`                         |
| `matched_scores()` | data-builder, backend | `{row_id: {axis: score}}` from the `judged` rows of the `matched` arm  |

**Edge cases**

- `write_meta` raises `ValueError` naming the missing and the unexpected keys.
- `add_cases` replaces the stored row of the same `row_id`. It first checks that every row holds exactly the
  columns of `cases` and raises `ValueError` otherwise, because `append` adds a column for an unknown key.
- `episode` returns `None` for a `row_id` the file holds no episode of. Its query binds `row_id` as a parameter.
- `target_names` returns an empty list for a file without episodes.
- `judged` and `matched_scores` return `None` as the `score` of a judgment that named no score.

---

## 5. data-builder

The lab job that builds `cdss-data.db` from one stored CDSS run. It runs in the CDSS environment from the root of
the CDSS repository, where CDSS finds its own configuration files.

### 5.1 DataBuilder

The orchestrator. `build()` returns the path of the published `cdss-data.db`.

**Algorithm**

1. `CdssAdapter.run_identity()` returns the `meta` of the file. A record it cannot name stops the build here.
2. `CdssAdapter.candidates()` returns every test-split ED visit as a `Candidate`.
3. `CaseSelector.rank(candidates)` returns one ordered list per label.
4. `CdssAdapter.episode_states()` returns the stored episodes: `row_id` to step count, or to `None` when the
   explanation was withheld.
5. Walk the list of each label from the top until `DATA_BUILDER_CASE_COUNT / 2` visits are taken or queued:
   - a visit whose explanation stands is taken;
   - a visit with no stored episode is queued, once per build;
   - every other visit is passed.
6. `CdssAdapter.explain(queued)`, then repeat from step 4 until the queue is empty.
7. `CdssAdapter.judge()`.
8. `DataPublisher.publish(meta, cases)` with one case row per taken visit: the fields of its `Candidate` and its
   step count.

**Edge cases**

- A list that ends before its half is taken or queued stops the build with a `RuntimeError` naming the label, the
  cases standing and the visits queued. The walk raises it before CDSS explains anything more.
- A rerun finds the stored episodes in step 4 and explains only the missing ones. A larger case count extends the
  same ranking, so the earlier cases stay.
- CDSS stores no episode for a visit whose journey acquired nothing. Such a visit is queued once and then passed.
- `DATA_BUILDER_CASE_COUNT` is even; `DataBuilderConfig` rejects an odd value at load.

**Config keys used:** `DATA_BUILDER_CASE_COUNT`

### 5.2 CaseSelector

`rank(candidates)` orders the ED visits of each label, the fullest first. A `Candidate` is a frozen dataclass:
`row_id`, `label`, `age`, `gender`, `panels_recorded`.

**Algorithm**

1. Group the candidates by `label`.
2. Sort each group by `row_id` and permute it with `numpy.random.default_rng([DATA_BUILDER_SELECTION_SEED, label])`.
3. Stable-sort each group by `panels_recorded`, descending.
4. Return `{label: [Candidate, ...]}`.

The permutation orders visits of equal fullness. The ranking depends on the split and the seed alone, so it is the
same in every build.

**Config keys used:** `DATA_BUILDER_SELECTION_SEED`

### 5.3 CdssAdapter

The seam to CDSS: every CDSS import of the repository is in this module.

| Method             | Returns                    | CDSS code it calls                                      |
|--------------------|----------------------------|---------------------------------------------------------|
| `candidates()`     | `list[Candidate]`          | `PatientIndex.all_visits()`, `LLMFeatureTextReader`     |
| `explain(row_ids)` | `None`                     | `BenchmarkRegistry`, `EvaluationManager.explain_rows()` |
| `episode_states()` | `dict[int, Optional[int]]` | `ExplanationStore.episodes()`                           |
| `judge()`          | `None`                     | `JudgeTask.run()`                                       |
| `run_identity()`   | `dict[str, str]`           | `BenchmarkRegistry` and the CDSS configuration classes  |

The constructor loads the CDSS inference, explanation and LLM configurations. CDSS's evaluation reads
`config/inference.yaml` and `config/explanation.yaml` by these fixed paths, and the adapter reads the same files.

- **`candidates`** maps each visit of the CDSS patient index to a `Candidate`: `y1` becomes `label`, and
  `panels_recorded` is the number of the visit's maskable features that hold text, from
  `LLMFeatureTextReader.recorded_counts()`.
- **`explain`** opens the record at `DATA_BUILDER_RECORD_DIR` through `BenchmarkRegistry` and builds
  `EvaluationManager` as the CDSS evaluation entry point does: the agent, cost and duration configurations of the
  record, and the files the `DATA_BUILDER_*_CONFIG` keys name. `EXPLANATION_DIR` of the agent configuration is set
  to `DATA_BUILDER_WORK_DIR`, so the explanations of the record stay as they are. `explain_rows` rolls each visit
  absent from the store to the end of its episode with the champion of the record, explains it and stores it in
  `explanation.db`.
- **`episode_states`** reads the stored episodes: the step count is the length of `snapshot["steps"]`, and `None`
  marks an episode stored without an `account`.
- **`judge`** runs `JudgeTask` on the work directory with the CDSS explanation configuration and the CDSS sample
  seed. The task scores the pairs it has not scored yet.
- **`run_identity`** returns the `META_KEYS` of `CdssDataStore`: `run_id` and `run_label` from the `meta.json` of the
  record, `cdss_commit` from `BenchmarkRegistry.git_commit()`, `target` as the label column `y1_hospitalize`,
  `explainer_model` from `LLM_MODEL`, and `judge_model` from the name of `JUDGE_MODEL_PATH`.

**Edge cases**

- `run_identity` raises `FileNotFoundError` for a directory without a `meta.json` that names a run, `ValueError`
  when `INFERENCE_OUTCOMES` names another outcome than `y1_hospitalize` alone, and `RuntimeError` outside a CDSS
  checkout.
- A record without a label takes its `run_id` as `run_label`.

**CDSS methods**

CDSS holds three methods written for the adapter: `PatientIndex.all_visits()`,
`LLMFeatureTextReader.recorded_counts()` and `EvaluationManager.explain_rows()`. `EvaluationManager.explain()`
takes an optional `quota` for `explain_rows`; without one it fills the sample of the record.

**Config keys used:** `DATA_BUILDER_RECORD_DIR`, `DATA_BUILDER_WORK_DIR`, `DATA_BUILDER_REWARD_CONFIG`,
`DATA_BUILDER_COMBINER_CONFIG`, `DATA_BUILDER_FEATURES_CONFIG`, `DATA_BUILDER_LLM_CONFIG`

### 5.4 DataPublisher

`publish(meta, cases)` turns CDSS's `explanation.db` into `cdss-data.db` and returns its path.

**Algorithm**

1. Copy `explanation.db` from the work directory to the `staging` folder of the output directory, as `cdss-data.db`.
2. Open `CdssDataStore` on the staging folder, then `write_meta(meta)` and `add_cases(cases)`.
3. Check every case: its episode has an `account`, and `matched_scores()` holds it on every axis the judge scored
   in the file. A judgment that named no score counts as held.
4. Move the staged file into the output directory with `os.replace`. A reader sees the previous file or the complete
   new one.

**Edge cases**

- A failed check raises `ValueError` listing the `row_id`s, and the published file stays as it was.
- A file the judge scored on no axis fails the check for every case.
- A work directory without `explanation.db` raises `FileNotFoundError`.

**Config keys used:** `DATA_BUILDER_WORK_DIR`, `DATA_BUILDER_OUTPUT_DIR`

### 5.5 Entry Point

`data_builder_main.py`. `main()` calls `setup_logging()`, parses the arguments with `parse_args`, loads
`DataBuilderConfig` and calls `DataBuilder(config).build()`.

```text
python -m data_builder.data_builder_main --config <path to data_builder.yaml>
```

---

## 6. Backend

The FastAPI application that replays the cases, runs the survey and owns `ratings.db`.

### 6.1 Application

`BackendApp` is the orchestrator. `create()` returns the FastAPI application: the routes of `SessionApi`, `SurveyApi`
and `AdminApi` under `/api`, the health route, the error handlers, and the built frontend as static files, with
`index.html` answering every path under `/d/` and `/admin`. Every route of `SessionApi` first asks
`SurveyService.check_open` whether its case is open to the doctor, so the survey's order holds on every address.

`BackendApp` opens one `CdssDataStore` on `BACKEND_DATA_DIR` and gives it to `SessionReplayer`, `SurveyService` and
`AdminService`.
The store opens a connection per call, so a new `cdss-data.db` placed in the folder serves the next request. A folder
without `cdss-data.db` stops the start with `FileNotFoundError`. It opens one `RatingsStore` on
`BACKEND_RATINGS_DIR`, creating `ratings.db` when the folder has none, and gives it to `LinkAuthenticator`,
`SurveyService` and `AdminService`.

`backend_main.py` holds `main()`: it calls `setup_logging()`, parses the arguments with `parse_args`, loads
`BackendConfig` and serves `BackendApp(config).create()` with uvicorn in one process, the single writer of
`ratings.db`.

| Path           | Holds                                                                    |
|----------------|--------------------------------------------------------------------------|
| `backend_*.py` | `BackendApp`, the entry point `main()`, `BackendConfig`                  |
| `api/`         | The routes of one API area each: `SessionApi`, `SurveyApi`, `AdminApi`   |
| `services/`    | `SessionReplayer`, `SurveyService`, `AdminService`                       |
| `store/`       | `RatingsStore` with `ratings_schema.sql`, `StoredRating`, `StoredDoctor` |
| `auth/`        | `LinkAuthenticator`, `LinkToken`                                         |
| `errors/`      | `NotFoundError`, `ConflictError`, `UnauthorizedError`                    |
| `models/`      | One request or response model per module                                 |

**Config keys used:** `BACKEND_HOST`, `BACKEND_PORT`, `BACKEND_DATA_DIR`, `BACKEND_RATINGS_DIR`, `BACKEND_STATIC_DIR`

**Environment used:** `CDSS_DEMO_ADMIN_SECRET`

### 6.2 SessionReplayer

Answers the session contract from the recorded episode of a case, read with `CdssDataStore.episode`. A session is
the pair of a case and the number of steps revealed, and the session id carries both: `<row_id>-<revealed>`. The
server keeps no session.

| Method                | Returns      | Behaviour                                                      |
|-----------------------|--------------|----------------------------------------------------------------|
| `start(row_id)`       | Session view | The view with no step revealed: the presentation               |
| `view(session_id)`    | Session view | The view of that session                                       |
| `step(session_id)`    | Session view | The view with one more step revealed, under its new session id |
| `row_id(session_id)`  | `int`        | The case the session id names, read from the id alone          |
| `explain(session_id)` | `str`        | The explanation of the episode                                 |

**The view of a session** with `k` of the `n` recorded steps revealed, built from the stored `snapshot`:

1. `steps` are the first `k` steps, each as the doctor sees it.
2. `probs` are `baseline_probs` for `k = 0`, else the `probs_after` of step `k`.
3. `cost_spent` and `duration_spent` are the sums over the `k` steps.
4. `alive` is `k < n`, and `termination_cause` is the stored one once `k = n`.
5. `row_id`, `visible`, `baseline_probs` and `target_names` are taken as stored.

**A step as the doctor sees it.** The doctor sees what was done and what it returned: tests done together, a
consultation, or the decision. How the agent arrived at the tests stays in CDSS. `SessionReplayer` is the one place
that reads the CDSS step dict:

| Recorded step       | Step view                                                                                   |
|---------------------|---------------------------------------------------------------------------------------------|
| `kind` is `consult` | `kind` `consult`, `text` is the answer, no tests                                            |
| `kind` is `stop`    | `kind` `stop`, no tests                                                                     |
| Every other step    | `kind` `tests`; `tests` are the tests listed under `members`; the step's own `display_name` |

`index`, `cost`, `duration`, `probs_before` and `probs_after` are taken as stored, so the risk after a `tests` step
is the risk after all its tests. The `display_name` of a `tests` step is the name CDSS gives its group of tests, such
as "Initial analysis"; the doctor reads it as the heading of the step.

**Edge cases**

- A step that is neither a consultation nor the decision and lists no test raises `ValueError` naming the case and
  the step.
- A `row_id` outside the `cases` table, and a session id that names no session, raise `NotFoundError`.
- `step` on an ended episode and `explain` on a running one raise `ConflictError`.
- `explain` of an episode whose `account` is NULL raises `NotFoundError`.

### 6.3 SurveyService

Runs the survey of one doctor over the survey's cases: the rows of `survey_cases`, the same for every doctor, in
`position` order. It reads the survey, the doctor's name and the ratings through `RatingsStore`, and the cases
through `CdssDataStore`.

| Method                                      | Returns       | Behaviour                                           |
|---------------------------------------------|---------------|-----------------------------------------------------|
| `survey(doctor_id)`                         | Survey state  | Doctor name, targets served, progress and next case |
| `cases(doctor_id)`                          | List of cases | The survey's cases in order, each with `rated`      |
| `check_open(doctor_id, row_id)`             |               | Passes for a case that is open to the doctor        |
| `rating(doctor_id, row_id)`                 | Rating        | The stored rating of the case                       |
| `submit(doctor_id, row_id, scores, review)` | Rating        | Stores the rating, replacing an earlier one         |

- **The target served** is the `target` of `meta`, named by `CdssDataStore.target_names()`.
- **Progress** counts the cases the doctor has rated against the size of the survey.
- **The next case** is the first case, in `position` order, that the doctor has not rated. With every case rated it
  is empty.
- **An open case** is a rated case or the next case. The cases after the next one open one by one, as the doctor
  rates.
- **`submit`** takes one score per question, each an integer from 1 to 10, asks `check_open`, and stores the rating
  with `RatingsStore.save_rating`, stamped with the current UTC time.

**Edge cases**

- A `row_id` outside the survey, and `rating` for a case the doctor has not rated, raise `NotFoundError`.
- `check_open` and `submit` raise `ConflictError` for a case that opens later.

### 6.4 AdminService

Serves the admin's three screens and the ratings export, from `CdssDataStore` and `RatingsStore`.

| Method                | Returns            | Behaviour                                                          |
|-----------------------|--------------------|--------------------------------------------------------------------|
| `doctors()`           | `DoctorsView`      | Every doctor with the progress and the link state                  |
| `add_doctor(name)`    | `DoctorLinkView`   | Adds a doctor with a new link; returns the link's token            |
| `new_link(doctor_id)` | `DoctorLinkView`   | Replaces the doctor's link with a new one; returns its token       |
| `revoke(doctor_id)`   |                    | Ends the doctor's link                                             |
| `survey()`            | `AdminSurveyView`  | The run, the number of doctors, and every case of CDSS-data        |
| `set_survey(row_ids)` | `AdminSurveyView`  | Stores these cases as the survey, in this order                    |
| `ratings()`           | `AdminRatingsView` | Every listed or rated case with the judge's scores and its ratings |
| `ratings_csv()`       | CSV text           | Every rating, one row each                                         |

- **A link token** is made by `LinkToken.new()`, returned to the admin once, and stored as `LinkToken.hashed(token)`
  alone. `new_link` replaces the stored hash and clears `revoked_at`, so the earlier link ends and a revoked doctor
  holds a valid link again.
- **The survey's cases** are counted as the doctors see them: the listed cases that CDSS-data holds, in `position`
  order.
- **`doctors`** reads the doctors and every rating once. `rated` counts the doctor's ratings of the survey's cases,
  `last_rating_at` is the latest `submitted_at` of the doctor, `link_valid` is true while `revoked_at` is NULL, and
  `total` is the size of the survey.
- **`survey`** fills `run` from `meta`, `CdssDataStore.target_names()` and the `cases` table: `visits` counts the
  cases and `positive` those with label 1. Each case carries its `cases` columns, its `position` in the survey,
  `rated_by`, the number of doctors who rated it, and `chief_complaint`, the text of the section named
  `Chief complaint` among the `visible` sections of its recorded snapshot. The cases come in `row_id` order.
- **`set_survey`** checks every `row_id` against the `cases` table, stores the list with `RatingsStore.set_survey`
  and returns `survey()`.
- **`ratings`** lists the survey's cases in their order, then the rated cases outside the survey in `row_id` order.
  Each case carries its `cases` columns, `chief_complaint`, `position`, every doctor's rating, and `judge`: the
  score of each axis from `CdssDataStore.matched_scores()`, which rate the case's own explanation.
- **`ratings_csv`** writes one row per rating with Python's `csv` module, ordered by doctor and case. The columns
  are `doctor_id`, `doctor_name`, `row_id`, `position`, one column per question in the order of `QUESTIONS`,
  `review` and `submitted_at`. The text is UTF-8 with a byte-order mark, which lets Excel show a review in any
  script.

**Edge cases**

- `new_link` and `revoke` raise `NotFoundError` for an unknown `doctor_id`. `revoke` of a revoked link keeps its
  first `revoked_at`.
- `set_survey` raises `NotFoundError` naming the cases CDSS-data does not hold. An empty list empties the survey.
- `chief_complaint` is `None` for a case without that section, and `position` is `None` for a case outside the
  survey. The CSV's `position` is empty for a rating of such a case.
- A `doctor_name` or `review` that starts with `=`, `+`, `-` or `@` is written to the CSV behind an apostrophe, so
  a spreadsheet shows it as text.

### 6.5 RatingsStore

`RatingsStore(ratings_dir)` extends `SqliteStore` with the file name `ratings.db` and the schema `ratings_schema.sql`,
which declares the four tables of `DATA_MODEL.md`. The backend process is the one writer of the file. A rating is
returned as `StoredRating`: `doctor_id`, `row_id`, `scores` (question to score), `review` and `submitted_at`. A
doctor is returned as `StoredDoctor`: `doctor_id`, `name`, `created_at` and `revoked_at`.

| Method                                | Caller              | Behaviour                                           |
|---------------------------------------|---------------------|-----------------------------------------------------|
| `add_doctor(name, token_hash)`        | `AdminService`      | Adds a doctor, created now; returns its `doctor_id` |
| `doctor_id(token_hash)`               | `LinkAuthenticator` | The doctor of this hash, while `revoked_at` is NULL |
| `doctor_name(doctor_id)`              | `SurveyService`     | The `name` of the doctor                            |
| `doctors()`                           | `AdminService`      | Every `doctors` row, by `doctor_id`                 |
| `replace_link(doctor_id, token_hash)` | `AdminService`      | Sets the doctor's hash and clears `revoked_at`      |
| `revoke(doctor_id)`                   | `AdminService`      | Sets `revoked_at` to now on a valid link            |
| `set_survey(row_ids)`                 | `AdminService`      | Replaces `survey_cases` with these cases, in order  |
| `survey()`                            | both services       | Every `survey_cases` `row_id`, by `position`        |
| `save_rating(...)`                    | `SurveyService`     | Replaces the rating and its `scores` rows           |
| `rating(doctor_id, row_id)`           | `SurveyService`     | The `ratings` row with its `scores`                 |
| `rated(doctor_id)`                    | `SurveyService`     | The `row_id` of every `ratings` row of the doctor   |
| `ratings()`                           | `AdminService`      | Every rating with its scores, by doctor and case    |

`save_rating` takes `doctor_id`, `row_id`, `scores`, `review` and `submitted_at`.

- **One transaction** holds each write of more than one row. `set_survey` deletes the rows and inserts one per case,
  with `position` 1, 2, ... in the given order. `save_rating` replaces the `ratings` row, deletes the case's `scores`
  rows and inserts one per question. A failed write leaves the earlier state in place.
- **Ratings of cases left out** of a new survey stay stored and return when the case is listed again.
- **Every query** binds its values as parameters.

**Edge cases**

- `doctor_id` returns `None` for an unknown hash and for a revoked link. `doctor_name` and `rating` return `None` for
  an unknown doctor and for a case without a rating.
- `add_doctor` and `replace_link` raise `ValueError` for a `token_hash` already recorded.
- `replace_link` and `revoke` return whether the doctor exists.
- `set_survey` raises `ValueError` for a `row_id` listed twice. The caller checks the cases against CDSS-data.
- `save_rating` takes scores the API model has checked. The schema's 1 to 10 check stays as the last guard.

### 6.6 LinkAuthenticator

`LinkAuthenticator(config, ratings)` holds the two checks the routes sit behind. Each takes the `Authorization`
header and reads the value after `Bearer`.

| Method                       | Dependency of      | Passes when                                           |
|------------------------------|--------------------|-------------------------------------------------------|
| `doctor_id(authorization)`   | Every doctor route | A valid link has the token's hash; returns its doctor |
| `check_admin(authorization)` | Every admin route  | The value equals the admin secret                     |

- **A link token** is `LinkToken.new()`: 32 random bytes from `secrets`, URL-safe. `LinkToken.hashed(token)` is its
  SHA-256 in hex. `AdminService` stores the hash and `doctor_id` looks the token up by it with
  `RatingsStore.doctor_id`, so `ratings.db` holds hashes alone.
- **The admin secret** is `BackendConfig.admin_secret`, read once at start. A secret shorter than 16 characters
  stops the start. `check_admin` compares with `hmac.compare_digest`, in constant time.
- **Any other outcome** raises `UnauthorizedError`, answered as 401 with `WWW-Authenticate: Bearer`: a missing or
  malformed header, an unknown or revoked token, a wrong secret. While no admin secret is set, `check_admin` raises
  for every request.
- **The log** records a refused request as a `WARNING` that names the check. The token and the secret stay out of
  it.

### 6.7 HTTP API

JSON over `/api`. The doctor's link is `https://<host>/d/<token>`, and the frontend sends the token on every call as
`Authorization: Bearer <token>`. The admin's calls go to `/api/admin` and carry the admin secret the same way. An
error answers `{"detail": "..."}`.

| Method | Path                                 | Body           | Answers            | Errors             |
|--------|--------------------------------------|----------------|--------------------|--------------------|
| `GET`  | `/api/health`                        |                | `HealthView`       |                    |
| `GET`  | `/api/survey`                        |                | `SurveyView`       | 401                |
| `GET`  | `/api/cases`                         |                | List of `CaseView` | 401                |
| `GET`  | `/api/cases/{row_id}/rating`         |                | `RatingView`       | 401, 404           |
| `PUT`  | `/api/cases/{row_id}/rating`         | `RatingBody`   | `RatingView`       | 401, 404, 409, 422 |
| `POST` | `/api/sessions`                      | `SessionStart` | `SessionView`, 201 | 401, 404, 409, 422 |
| `GET`  | `/api/sessions/{session_id}`         |                | `SessionView`      | 401, 404, 409      |
| `POST` | `/api/sessions/{session_id}/step`    |                | `SessionView`      | 401, 404, 409      |
| `POST` | `/api/sessions/{session_id}/explain` |                | `ExplainView`      | 401, 404, 409      |

The admin routes:

| Method   | Path                                  | Body         | Answers               | Errors        |
|----------|---------------------------------------|--------------|-----------------------|---------------|
| `GET`    | `/api/admin/doctors`                  |              | `DoctorsView`         | 401           |
| `POST`   | `/api/admin/doctors`                  | `DoctorBody` | `DoctorLinkView`, 201 | 401, 422      |
| `POST`   | `/api/admin/doctors/{doctor_id}/link` |              | `DoctorLinkView`      | 401, 404      |
| `DELETE` | `/api/admin/doctors/{doctor_id}/link` |              | 204                   | 401, 404      |
| `GET`    | `/api/admin/survey`                   |              | `AdminSurveyView`     | 401           |
| `PUT`    | `/api/admin/survey`                   | `SurveyBody` | `AdminSurveyView`     | 401, 404, 422 |
| `GET`    | `/api/admin/ratings`                  |              | `AdminRatingsView`    | 401           |
| `GET`    | `/api/admin/ratings.csv`              |              | `text/csv` file       | 401           |

The ratings download answers with `Content-Disposition: attachment; filename="ratings.csv"`.

**Models**

- **`HealthView`**: `status`.
- **`SurveyView`**: `doctor_name`, `targets` (list of `TargetView`), `rated`, `total`, `next_row_id`.
- **`TargetView`**: `id`, `name`.
- **`CaseView`**: `row_id`, `position`, `age`, `gender`, `rated`.
- **`RatingBody`**: `scores` (question to score), `review`.
- **`RatingView`**: `row_id`, `scores`, `review`, `submitted_at`.
- **`SessionStart`**: `row_id`.
- **`SessionView`**: `session_id`, `row_id`, `visible` (list of `SectionView`), `steps` (list of `StepView`),
  `baseline_probs`, `probs`, `cost_spent`, `duration_spent`, `alive`, `termination_cause`, `target_names`.
- **`SectionView`**: `display_name`, `text`.
- **`StepView`**: `index`, `kind` (`tests`, `consult` or `stop`), `display_name`, `tests` (list of
  `StepTestView`), `text`, `cost`, `duration`, `probs_before`, `probs_after`.
- **`StepTestView`**: `display_name`, `text`.
- **`ExplainView`**: `text`.
- **`DoctorsView`**: `total`, `doctors` (list of `DoctorView`).
- **`DoctorView`**: `doctor_id`, `name`, `rated`, `last_rating_at`, `link_valid`.
- **`DoctorBody`**: `name`, trimmed, 1 to 80 characters.
- **`DoctorLinkView`**: `doctor_id`, `name`, `token`.
- **`AdminSurveyView`**: `run` (`RunView`), `doctors`, `cases` (list of `AdminCaseView`).
- **`RunView`**: `run_label`, `cdss_commit`, `target_name`, `explainer_model`, `judge_model`, `visits`, `positive`.
- **`AdminCaseView`**: `row_id`, `age`, `gender`, `chief_complaint`, `panels_recorded`, `step_count`, `label`,
  `position`, `rated_by`.
- **`SurveyBody`**: `row_ids`, in survey order.
- **`AdminRatingsView`**: `judge_model`, `doctors`, `cases` (list of `RatedCaseView`).
- **`RatedCaseView`**: `row_id`, `position`, `age`, `gender`, `chief_complaint`, `label`, `judge` (axis to score),
  `ratings` (list of `DoctorRatingView`).
- **`DoctorRatingView`**: `doctor_id`, `doctor_name`, `scores`, `review`, `submitted_at`.

The fields of `SessionView` carry the meaning of the CDSS session view, and `StepView` is the step as the doctor sees
it (section 6.2). The questions of
`scores` are the values of `scores.question` in `DATA_MODEL.md`. The outcome label of a case is in the admin's
`AdminCaseView` and `RatedCaseView` alone, and a link token in `DoctorLinkView` alone.

**Errors**

| Status | Raised as           | Meaning                                                                             |
|--------|---------------------|-------------------------------------------------------------------------------------|
| 401    | `UnauthorizedError` | The link token is missing, unknown or revoked; the admin secret is missing or wrong |
| 404    | `NotFoundError`     | Unknown case, session, rating or doctor                                             |
| 409    | `ConflictError`     | `step` on an ended episode, `explain` on a running one, a case that opens later     |
| 422    | Model validation    | A missing question, a score outside 1 to 10, a blank name, a case listed twice      |

---

## 7. Frontend

The React application served by the backend, in TypeScript, built with Vite and styled with Tailwind. The screens are
function components with hooks. The browser code behind them, the server calls, the words, the input checks and the
formatting, is classes, one class per file.

### 7.1 Structure

The sources are under `frontend/src`: one folder for the doctor's side, one for the admin's, and beside them the
files both use.

| Path              | Holds                                                                               |
|-------------------|-------------------------------------------------------------------------------------|
| `main.tsx`        | The routes under `/d/:token` and under `/admin`, and the root render                |
| `doctor/`         | `Frame.tsx`, the doctor's four screens, their classes and `doctor-parts.tsx`        |
| `admin/`          | `AdminFrame.tsx`, the admin's four screens, their classes and `admin-parts.tsx`     |
| `<Name>Page.tsx`  | One screen: its function component, and its route with `loader` and `action`        |
| `<class-name>.ts` | One class                                                                           |
| `parts.tsx`       | The parts both sides share: `Heading`, and the button and box styles                |
| `api/schema.ts`   | The API types, generated by `openapi-typescript` from the backend's `/openapi.json` |

A route's `loader` reads what its screen shows, and its `action` sends what its form submits; both call `DemoApi` on
the doctor's side and `AdminApi` on the admin's. A screen takes its data with `useLoaderData()` and submits with the
router's `Form`. Component state holds only what the screen itself changes.

### 7.2 Classes

| Class          | File                     | Does                                                                   |
|----------------|--------------------------|------------------------------------------------------------------------|
| `ApiCall`      | `api-call.ts`            | One call to `/api` with a bearer value, and its answer read            |
| `DemoPaths`    | `demo-paths.ts`          | The addresses of the doctor's screens under the personal link          |
| `DemoTexts`    | `demo-texts.ts`          | The words of every screen, by key                                      |
| `FormCheck`    | `form-check.ts`          | The interface of a form's check before it is sent                      |
| `DemoApi`      | `doctor/demo-api.ts`     | One static method per doctor endpoint, typed by the generated schema   |
| `RatingCheck`  | `doctor/rating-check.ts` | The check of the rating form: every question answered                  |
| `RatingForm`   | `doctor/rating-form.ts`  | The rating body, built from the submitted form                         |
| `RiskFormat`   | `doctor/risk-format.ts`  | A predicted risk as a percentage                                       |
| `StepWords`    | `doctor/step-words.ts`   | The label and the heading of a journey step                            |
| `VisitOrder`   | `doctor/visit-order.ts`  | The survey's visits in order: a visit's neighbours, and which are open |
| `AdminApi`     | `admin/admin-api.ts`     | One static method per admin endpoint, typed by the generated schema    |
| `AdminSession` | `admin/admin-session.ts` | The admin secret of this browser tab                                   |
| `AdminPaths`   | `admin/admin-paths.ts`   | The addresses of the admin's screens, and a doctor's whole link        |
| `DoctorStats`  | `admin/doctor-stats.ts`  | The three counts above the doctors table                               |
| `SurveyOrder`  | `admin/survey-order.ts`  | The survey list as the admin edits it: put in, take out, move          |
| `CaseFilter`   | `admin/case-filter.ts`   | The rows the survey table shows under its two filters                  |
| `RatingFilter` | `admin/rating-filter.ts` | The visits the ratings screen shows under its two filters              |
| `DoctorCheck`  | `admin/doctor-check.ts`  | The check of the add-a-doctor form: a name                             |
| `FileSave`     | `admin/file-save.ts`     | A file the server answered, saved through the browser's download       |
| `DateFormat`   | `admin/date-format.ts`   | A stored time as a short local date and time                           |
| `ScoreFormat`  | `admin/score-format.ts`  | A score as the ratings table shows it                                  |

- **`ApiCall`** sends the bearer value as the `Authorization` header and a body as JSON. It returns the JSON answer,
  nothing for a 204, or the file of a download. The statuses its caller names read as `null`; any other error
  answer throws, which the route's error element shows.
- **`DemoApi`** sends the link token. Where a screen has a place to lead to, a 404 and a 409 read as `null`.
- **`AdminApi`** sends the secret of `AdminSession`. A 401 on a loader's call ends the session and reads as `null`,
  which leads to the sign-in.
- **`AdminSession`** keeps the secret in the tab's session storage: a reload stays signed in, and a closed tab is
  signed out. `open(secret)` signs in and `close()` signs out.
- **`SurveyOrder`** and **`CaseFilter`** are pure: each takes the list and returns a new one.
- **`DemoTexts`** has `get(key)`, and `fill(key, places)` for a text with `{{name}}` places.
- **`FormCheck`** has one method, `check(form)`, which returns a message per field; no message lets the form go.

### 7.3 Screens

The doctor's paths are under `/d/:token`.

| Screen            | Path                      | Loader                       | Action                       |
|-------------------|---------------------------|------------------------------|------------------------------|
| `HomePage.tsx`    | (index)                   |                              |                              |
| `PatientPage.tsx` | `case/:rowId`             | Starts the session           |                              |
| `JourneyPage.tsx` | `session/:sessionId`      | The session                  | Steps, to the new session id |
| `RatingPage.tsx`  | `session/:sessionId/rate` | Session, explanation, rating | Submits, to the next visit   |

- **The frame's loader** reads the survey state and the survey's cases, which every screen under it uses. The
  screens name a case by its place in the order: "Visit 2 of 20".
- **Home** shows the progress, Start or Continue, which leads to the next unrated visit, and the visits by number.
  A rated visit and the next one lead to their patient screen; a later one waits its turn.
- **Patient** carries the arrows to the visit before and the visit after, each active when that visit is open.
  It shows the presentation and the baseline risk. Start journey leads to the journey screen.
- **Journey** shows the revealed steps with their results and the risk after each. A step of one test carries the
  test's name as its heading; a step of several lists them under the name of the group, such as
  "Initial analysis". Next step reveals one step and Run to the end reveals the rest; each replaces the address, so
  Back leaves the journey. Once the episode has ended, Rate leads to the rating screen.
- **Rating** asks about the test decisions first, then shows the explanation with its three questions and the
  review. A stored rating fills the form. `RatingCheck` runs before the form is sent, and a question's message
  leaves once it has its score. Submit leads to the visit after this one, and to home after the last.
- **Addresses:** the address of a visit that is not open, and a session address that names no session, lead home.
  The rating address of a running session leads to its journey.
- **Layout:** one column on a phone. On a wide window the journey stands beside the presentation, and the rating
  beside the presentation and the journey, which stay in view while the questions scroll.

The admin's paths are under `/admin`.

| Screen                 | Path      | Loader                       | Action                                          |
|------------------------|-----------|------------------------------|-------------------------------------------------|
| `AdminSignInPage.tsx`  | `sign-in` |                              | Tries the secret, to the doctors screen         |
| `AdminDoctorsPage.tsx` | (index)   | The doctors                  | Adds a doctor, makes a new link, revokes a link |
| `AdminSurveyPage.tsx`  | `survey`  | The run and the cases        | Saves the survey                                |
| `AdminRatingsPage.tsx` | `ratings` | The cases with their ratings |                                                 |

- **The admin frame's loader** leads to the sign-in while `AdminSession` holds no secret. Its top bar leads to the
  three screens, downloads the ratings, with `AdminApi.ratingsCsv()` saved by `FileSave`, and signs out.
- **Sign in** has one field. Its action opens the session with the secret and calls `AdminApi.doctors()`; a refused
  secret closes the session and shows the message.
- **Doctors** shows the three counts of `DoctorStats` and the table: progress, last rating, link state, New link
  and Revoke. New link and Revoke ask for confirmation first, in the row, since each ends the link the doctor
  holds. Add a doctor is checked by `DoctorCheck`. A new link's token comes back as the action's data, and the
  screen shows the whole link, from `AdminPaths.doctorLink`, with Copy, until the admin leaves the screen.
- **Survey** shows the run and one table of every case, the survey's cases first in their order. Component state
  holds the list being edited, which a row's checkbox and two arrows change through `SurveyOrder`, and the two
  filters of `CaseFilter`. Save survey is active while the list differs from the stored one, and sends the list in
  its order.
- **Ratings** shows one block per visit: the judge's row with its score of each axis, then a row per doctor with the
  four scores, the review and the submission time. Component state holds the two filters of `RatingFilter`: one
  doctor or all, and the visits with a rating or every survey visit.
- **Layout:** the admin's screens are laid out for a wide window. On a phone their tables scroll sideways.

| Part           | File           | Shows                                              | Used by                  |
|----------------|----------------|----------------------------------------------------|--------------------------|
| `Heading`      | `parts`        | A heading with the line under it                   | Both sides               |
| `TopLine`      | `doctor-parts` | The way back, the visit's number, the visit arrows | Patient, journey, rating |
| `Presentation` | `doctor-parts` | The `visible` sections of the case                 | Patient, journey, rating |
| `StepCard`     | `doctor-parts` | One step: its tests and results, risk after it     | Journey, rating          |
| `RiskValue`    | `doctor-parts` | A predicted risk as a percentage                   | Patient, journey         |
| `ScoreRow`     | `doctor-parts` | One question with its ten score buttons            | Rating                   |
| `Tile`         | `admin-parts`  | A count under its label                            | Doctors                  |
| `ProgressBar`  | `admin-parts`  | A doctor's progress through the survey             | Doctors                  |
| `LinkState`    | `admin-parts`  | Whether a doctor's link is valid or revoked        | Doctors                  |

### 7.4 Client State

The URL holds the state: the link token, the case and the session id, read as route parameters. A loader reads
everything else from the API when its screen shows, so a reload or a reopened link returns to the same place. A
submitted rating runs the frame's loader again, which brings the progress up to date. The
rating form keeps its values in its own inputs until Submit.

On the admin's side, `AdminSession` holds the secret for the browser tab, and the survey screen's component state
holds the list being edited until Save.

---

## 8. Analysis

The lab job that compares the doctors' ratings with the judge.

### 8.1 RatingsAnalysis

The orchestrator: `report()`.

### 8.2 RatingsLoader

The ratings CSV and the judge scores of CDSS-data.

### 8.3 AgreementMetrics

Agreement among the doctors, and between the doctors and the judge.

### 8.4 ReportWriter

---

## 9. Testing Hooks

The injection points, the fakes for CDSS and the stores, and the fixtures.

---

## 10. Security

How the measures of `ARCHITECTURE.md` are implemented: token generation and hashing, input validation, error bodies.
