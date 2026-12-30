# CDSS-Demo-App Detailed Design

How each component of CDSS-Demo-App is built: its classes, the rules they follow and the decisions that shape them.
The components, flows and deployment are in `ARCHITECTURE.md`, the tables in `DATA_MODEL.md`, and the configuration
keys in `CONFIGURATION.md`. Method signatures, request and response fields, and edge cases are in the code and in the
backend's `/openapi.json`; this document names them only where a decision depends on them.

## Table of Contents

1. [Module Decomposition](#1-module-decomposition)
2. [Cross-Cutting Concerns](#2-cross-cutting-concerns)
3. [Class Overview](#3-class-overview)
4. [cdss-data](#4-cdss-data)
5. [data-builder](#5-data-builder)
6. [Backend](#6-backend)
7. [Frontend](#7-frontend)
8. [lab-mcp](#8-lab-mcp)
9. [Analysis](#9-analysis)
10. [Testing Hooks](#10-testing-hooks)
11. [Security](#11-security)

---

## 1. Module Decomposition

**Orchestrator pattern.** Each Python component has one orchestrator class that owns its top-level pipeline and
composes focused sub-classes, one per concern. The orchestrator takes each sub-class as an optional constructor
argument and builds the missing ones from its configuration, so a test passes a fake.

```python
class DataBuilder:
    def __init__(self, config: DataBuilderConfig, adapter: CdssAdapter | None = None,
                 selector: CaseSelector | None = None, publisher: DataPublisher | None = None) -> None: ...
    def build(self) -> Path: ...
```

**Component boundaries.** One package per component; a package imports only the packages that section 4 of
`ARCHITECTURE.md` lists for it. CDSS is imported by `data_builder/cdss_adapter.py` alone. Components exchange files:
`cdss-data.db`, which reaches the backend through its upload route, and the ratings CSV.

**File naming.**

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

**Encapsulation.**

- The public interface of a class is its public methods; every helper carries the `_` prefix.
- Values passed between classes are frozen dataclasses; rows exchanged with a store are dicts keyed by column name.
- A class receives its typed configuration in the constructor.
- A store class is the sole owner of the SQL of its tables.
- `SessionReplayer` is the one class that reads CDSS's step dict.
- Every word a screen shows is in `frontend/src/demo-texts.ts`.

---

## 2. Cross-Cutting Concerns

**Configuration.** Each component has one configuration class on ai-runtime's `YamlConfig`, written as the CDSS
configuration modules are: `parse_args` is the module's only module-level function, validators check each key, and
directories are offered as `Path` properties. The entry point loads it once with `from_yaml` and passes it down, so an
invalid key stops the start. A key carries its component's prefix. A secret comes from the environment:
`BackendConfig.admin_secret` reads `CDSS_DEMO_ADMIN_SECRET`. lab-mcp is the exception: it runs in its own virtual
environment without ai-runtime, so `LabMcpConfig` is a frozen pydantic model read with PyYAML.

**Logging.** Every module takes its logger at module level with `logging.getLogger(__name__)`. Entry points call
ai-runtime's `setup_logging()`; the backend runs uvicorn with `log_config=None` and holds the request log at
`WARNING`. lab-mcp logs to stderr, since stdout carries the MCP messages. A log line carries ids and counts: record
text, explanations, reviews and tokens stay out of the logs.

**Shared code.**

| Code            | From        | Used by                                 |
|-----------------|-------------|-----------------------------------------|
| `CdssDataStore` | `cdss-data` | data-builder, backend, analysis         |
| `CdssDataFile`  | `cdss-data` | backend                                 |
| `SqliteStore`   | ai-runtime  | `CdssDataStore`, `RatingsStore`         |
| `YamlConfig`    | ai-runtime  | Every configuration class but lab-mcp's |
| `setup_logging` | ai-runtime  | Every entry point but lab-mcp's         |

---

## 3. Class Overview

```text
cdss-data
CdssDataStore (SqliteStore)    the meta and cases tables; reads episodes and judged; the shared case check
CdssDataFile                   checks a file from elsewhere before it is opened as the store

data-builder
DataBuilder (orchestrator)     build(): select, roll, explain, judge, publish
├── CdssAdapter                the seam to CDSS: every CDSS import of the repository
├── CaseSelector               ranks the ED visits of each label
└── DataPublisher              completes, checks and publishes cdss-data.db

backend
BackendApp (orchestrator)      the FastAPI application: routes, stores, services, errors, frontend, /mcp
├── LinkAuthenticator          doctor links, the admin secret, the access tokens; TryLimiter per token kind
├── SessionReplayer            the session contract answered from a recorded episode
├── SurveyService              one doctor's survey: state, order, ratings
├── AdminService               doctors and links, the survey, ratings and export, access tokens
├── DataUploader               receives, checks and keeps an uploaded run (RunArchive)
├── SurveyMcp                  the cdss-survey MCP server behind McpGate, answered by SurveyAssistant
│   └── SurveyAssistant        VisitIndex (VisitTextIndex), VisitPicker
├── RatingsStore (SqliteStore) ratings.db
└── SessionApi, SurveyApi, AdminApi, UploadApi    the routes of each API area

frontend
main.tsx                       the routes under /d/:token and under /admin
├── doctor/                    Frame, Home, Welcome, Patient, Journey, Rating screens; their classes and parts
├── admin/                     AdminFrame; Sign-in, Doctors, Survey, Ratings, Access screens; classes and parts
└── shared                     ApiCall, DemoPaths, DemoTexts, FormCheck, parts

lab-mcp
UploadMcp (orchestrator)       the cdss-upload MCP server
└── DataSender                 sends a file to the upload route with the upload token
```

---

## 4. cdss-data

The shared package that owns `cdss-data.db`: CDSS's explanation store with two tables added.

**`CdssDataStore(data_dir)`** extends `SqliteStore` with the file `cdss-data.db` and `cdss_data_schema.sql`. It owns
`meta`, the run identity, which must hold exactly `META_KEYS`, and `cases`, one row per survey case with what the
survey lists and filters on. It reads CDSS's `episodes`, with their JSON columns decoded, and `judged`.
`judge_scores()` gives the judge's score of each case on every axis: the `matched` score of its explanation on
`faithful` and `clinical`, and the `trace` score of its tests on `order`. `unexplained(row_ids)` is the one case
check, run by the data-builder's publish and the backend's upload: a case needs an explanation and a judge score on
every axis the judge scored in the file.

**`CdssDataFile.problems(path)`** checks a file as it arrived, before the store opens it (the store would create its
tables): the SQLite header, a quick integrity check in read-only, defensive mode, no trigger or view, the four tables,
every key of the run identity, and at least one case. It returns sentences that name no case.

---

## 5. data-builder

The lab job that builds `cdss-data.db` from one stored CDSS run. It runs in the CDSS environment from the root of the
CDSS repository:

```text
python -m data_builder.data_builder_main --config <path to data_builder.yaml>
```

**`DataBuilder.build()`**

1. `CdssAdapter.run_identity()` names the run; a record it cannot name stops the build.
2. `CdssAdapter.candidates()` lists every test-split ED visit, and `CaseSelector.rank` orders those of each label.
3. Each label's list is walked from the top until half of `DATA_BUILDER_CASE_COUNT` is taken: a visit whose stored
   episode has an explanation is taken, one with no episode is queued for CDSS to explain, once, and any other is
   passed. Explaining and walking repeat until nothing is queued; a list that runs out stops the build.
4. `CdssAdapter.judge()` scores the explanations not yet scored.
5. `DataPublisher.publish` writes the run identity and the case rows, and publishes the file.

A rerun explains only the missing episodes, and a larger case count extends the same ranking.

**`CaseSelector`** ranks the visits of each label fullest first: sorted by `row_id`, permuted with
`numpy.random.default_rng([DATA_BUILDER_SELECTION_SEED, label])`, then stable-sorted by the number of recorded panels.
The ranking depends on the split and the seed alone.

**`CdssAdapter`** is the seam to CDSS. It lists the candidates from CDSS's patient index, rolls and explains episodes
through CDSS's evaluation manager into `DATA_BUILDER_WORK_DIR`, so the record's own explanations stay as they are,
reads the stored episodes, runs CDSS's judge task, and reads the run identity from the record and the CDSS
configuration. CDSS holds three methods written for it: `PatientIndex.all_visits()`,
`LLMFeatureTextReader.recorded_counts()` and `EvaluationManager.explain_rows()`.

**`DataPublisher`** copies CDSS's `explanation.db` to a staging folder, completes it with the run identity and the
case rows, runs `unexplained` on every case, and moves it into place with `os.replace`, so a reader sees the previous
file or the complete new one. A failed check leaves the published file as it was.

---

## 6. Backend

The FastAPI application that replays the cases, runs the survey, receives runs and owns `ratings.db`.

### 6.1 Application

`BackendApp.create()` returns the application: the routes of `SessionApi`, `SurveyApi`, `AdminApi` and `UploadApi`
under `/api`, the health route, the cdss-survey MCP at `/mcp`, the error handlers, and the built frontend, whose
`index.html` answers every path under `/d/` and `/admin`. The lifespan keeps the MCP session manager running.
`backend_main.py` serves it with uvicorn in one process, the single writer of `ratings.db`.

One `CdssDataStore` on `BACKEND_DATA_DIR` serves every service. It opens a connection per call, so a new
`cdss-data.db` in the folder serves the next request; a folder without one stops the start. One `RatingsStore` on
`BACKEND_RATINGS_DIR` holds the doctors, the survey, the ratings and the access tokens. The API description,
`/openapi.json`, is served when `BACKEND_API_DOCS` is on: in development, where the frontend's types are generated
from it, and not in the container.

Errors are raised as exceptions and answered as JSON `{"detail": ...}`:

| Status | Raised as                              | When                                                       |
|--------|----------------------------------------|------------------------------------------------------------|
| 401    | `UnauthorizedError`                    | A missing or wrong link, secret or token                   |
| 404    | `NotFoundError`                        | An unknown case, session, rating or doctor                 |
| 409    | `ConflictError`                        | The wrong moment: a case not open yet, a run already kept  |
| 413    | `TooLargeError`                        | An upload over `BACKEND_UPLOAD_MAX_MB`                     |
| 422    | Model validation, `InvalidUploadError` | A bad request body; an uploaded file's problems, as a list |
| 429    | `TooManyTriesError`                    | The pause after repeated wrong tokens                      |

### 6.2 Sessions and the Journey

`SessionReplayer` answers the session contract of the CDSS inference service from a recorded episode. A session is a
case and the number of its steps revealed, and its id carries both, `<row_id>-<revealed>`, so the server keeps no
session. A view holds the presentation, the revealed steps, and the final risk once every step is revealed; the
explanation opens only once every step is revealed. The risk carries the name of the case's own target, from
`TargetNames`; a case without a target keeps the name in its journey.

**A step as the doctor sees it.** CDSS's hierarchical agent records each test as an `acquire` step of its own. The
tests one action ordered follow each other with the same `step`. The doctor sees them as one step, headed by its
number: the same steps the CDSS judge reads in its trace. The sub-policy that ordered a test, its `group`, is never
shown to the doctor. A test without a `step` is a step of its own; a consultation and the decision keep their kind. A
step of an earlier CDSS format lists its tests under `members`. Risks on arrival and after a step, which some journeys
lack, are never read or sent. Steps are numbered from 1, and the session id counts them. `step_count` and `summary`
give the same journey to the admin's survey table and to the MCP.

### 6.3 Survey

Each doctor has a list of cases in an order of its own, stored in `doctor_cases`. `SurveyService` gives a doctor the
progress and the next case: the first unrated one in order. A case is open when the doctor rated it or it is the next
one, so the order holds on every address; every session route checks it. A rating has a score from 1 to 10 per question
and an optional review; submitting again replaces it. Cases taken out of a list keep their ratings.

`DoctorLists` is the one place that changes a list, for the admin and for the MCP. It keeps each ED visit with one
doctor: the one whose list holds a case of it, or who rated one. Cases that name a target are numbered by their visit
and one more digit, so `VisitNumbers` tells which cases are the same visit. A case has a kind, `agent`, `real` or
`control`, from the `kind` of its row, and `agent` where the row names none. A
control has a `control_type`, `other_tests` or `reversed`, where the file gives one. Only the admin and the MCP see
either.

### 6.4 Admin

`AdminService` answers the admin's screens:

- **Doctors** with their progress, last rating and link state. A link token is made once, returned once, and stored
  as its SHA-256 hash; a new link ends the earlier one, and a revoked link keeps the doctor and the ratings.
  Only a doctor with no ratings can be deleted, which frees the visits of the list.
- **The survey screen**: the run's identity, the doctors, and for the picked doctor every case the list may hold, with
  its target, kind, chief complaint, words of presentation, steps, outcome and place in the list.
- **Ratings** with the judge's scores beside them, and the CSV export: one row per rating, UTF-8 with a byte
  order mark, and a cell that starts like a formula written behind an apostrophe.
- **Access tokens**: when each kind was made, and a new token of a kind, returned once.

### 6.5 Stores

**`RatingsStore`** owns `ratings.db` (tables in `DATA_MODEL.md`). The backend process is its one writer; every write
of more than one row is one transaction, and every query binds its values. Tokens are stored as hashes. A choice made
through the MCP keeps the doctor's earlier list in `doctor_undo` for one undo. A file with one survey for all doctors
is carried over once: each of its cases goes to the doctor who rated it first, and the others are free.

**`RunArchive`** keeps one file per run in `runs/<run_id>.db` beside `cdss-data.db` and puts one of them in place as
the active run. Every copy is written beside its target, flushed and renamed, and no file of the archive is ever
replaced or deleted. A run id must be a plain file name.

### 6.6 Access

`LinkAuthenticator` holds every check; each reads the value after `Bearer` in the `Authorization` header.

| Check          | Passes for                                  | Guards                  |
|----------------|---------------------------------------------|-------------------------|
| `doctor_id`    | A valid link token, found by its hash       | Every doctor route      |
| `check_admin`  | The admin secret, compared in constant time | Every admin route       |
| `check_upload` | The upload token, or the admin secret       | The upload route        |
| `check_claude` | The Claude token                            | `/mcp`, through McpGate |

The access tokens, `upload` and `claude` (`AccessKind`), are made on the Access screen; each kind has one valid token,
and a token does nothing beyond its kind. A `TryLimiter` per kind refuses every request for 15 minutes after 10
refused tries; it counts all clients together, since behind the proxy the backend does not see who sent a request.

### 6.7 Upload

`DataUploader` takes one upload at a time. It streams the body to a folder of its own under `incoming/`, stopping at
`BACKEND_UPLOAD_MAX_MB`, then checks the file with `CdssDataFile` and `unexplained`. A run already kept or active is
refused, so a file never replaces another. The active run is kept in the archive, then the new one. The new run
becomes active unless a doctor already rated one of its cases and the target, the journey or the explanation of that
case changed: the rating would then stand beside an explanation the doctor never saw; such a run is kept, not
activated. The answer names the run,
its counts and whether it is active, and names no case. Whatever fails, the kept runs and the active run stay.

### 6.8 cdss-survey MCP

The MCP server at `/mcp`: streamable HTTP, stateless, JSON answers, behind `McpGate`, which lets only the Claude
token through. `SurveyMcp` holds nine tools, each a call of `SurveyAssistant`:

| Tool             | Does                                                                         |
|------------------|------------------------------------------------------------------------------|
| `describe`       | The run, its visits by target, kind and outcome, the ranges, the doctors     |
| `count`          | How many visits match a `VisitFilter`, by outcome                            |
| `list`           | The visits that match a `VisitFilter`, one row each, up to 200 at a time     |
| `show`           | One visit in full, by its number: presentation, journey, explanation         |
| `explanations`   | The explanation texts of the visits that match, or of a doctor's list        |
| `choose`         | Picks N matching visits, or N of each kind, for a doctor's list              |
| `select`         | Puts the visits of given numbers in a doctor's list, in that order           |
| `undo_choose`    | Puts back a doctor's list as it was before the last `choose` or `select`     |
| `survey_summary` | The lists now, in numbers: one doctor's, or all                              |

`VisitIndex` keeps one `VisitFeatures` per case (target, kind, outcome, age, sex, chief complaint, words, steps,
tests, sub-policies, final risk) and a full-text index of each visit's presentation and test results, both rebuilt
when `cdss-data.db` changes. `VisitPicker` filters and draws: "mixed" with `random.Random(seed)`, outcomes alternated
when half positive and kinds shuffled, or "fewest_words"; no choice takes one ED visit twice. A doctor is named by
name or number. A prediction counts as right when the final risk, read at 50%, agrees with the outcome. A visit's
target is the `target` of its case row where the file has one, else the run's `target` in `meta`, by its short name:
`y1`, `y2` or `y3`. In a run of several targets whose case rows name none, it is `unknown`. `list`,
`show` and `explanations` alone answer with single visits: the `row_id` with the values, the visit in full, or the
explanation. Every other answer is numbers, ranges, and the names of targets, kinds, sub-policies and doctors.

### 6.9 HTTP API

JSON over `/api`, with the token or secret as `Authorization: Bearer`. The routes by area:

| Area     | Routes                                                                 | Takes                   |
|----------|------------------------------------------------------------------------|-------------------------|
| Service  | `GET /api/health`                                                      | Nothing                 |
| Survey   | `/api/survey`, `/api/cases`, `/api/cases/{row_id}/rating`              | The doctor's link token |
| Sessions | `/api/sessions`, `/api/sessions/{id}`, `.../step`, `.../explain`       | The doctor's link token |
| Admin    | `/api/admin/doctors`, `/survey`, `/ratings`, `/ratings.csv`, `/access` | The admin secret        |
| Upload   | `PUT /api/upload`, the file as the body                                | Upload token or secret  |
| MCP      | `/mcp`                                                                 | The Claude token        |

The models are the backend's pydantic classes in `models/`. The outcome label travels in the admin's views alone, a
link token in `DoctorLinkView` alone and an access token in `AccessTokenView` alone.

---

## 7. Frontend

The React application served by the backend, in TypeScript, built with Vite and styled with Tailwind.

**Structure.** `frontend/src` holds `main.tsx` with the routes, `doctor/` and `admin/` with each side's screens,
classes and parts, and the shared files: `ApiCall`, `DemoPaths`, `DemoTexts`, `FormCheck`, `parts.tsx`, and
`api/schema.ts`, the API types generated by `openapi-typescript` from `/openapi.json`. Screens are function components
with hooks; the browser code behind them, the server calls, words, input checks and formatting, is classes, one per
file. A route's `loader` reads what its screen shows and its `action` sends what its form submits, through `DemoApi`
or `AdminApi`; component state holds only what the screen itself changes.

**Doctor's screens**, under `/d/:token`:

- **Home**: progress, Start or Continue, and the visits by number; the first time, the welcome takes its place.
- **Welcome**: the survey introduced in Hebrew, right to left; shown once per link and browser (`WelcomeSeen`).
- **Patient**: the presentation, with arrows to the open visits beside it.
- **Journey**: the steps revealed one at a time or all at once, each with its tests and results, and the
  final risk at the end, by the target's name; each step replaces the address, so Back leaves the journey.
- **Rating**: the tests and their order first, then the explanation and its two questions, then the review.

**Admin's screens**, under `/admin`: **Sign in**, **Doctors** (new link, revoke and delete ask first; the name is
edited in place), **Survey** (the run, the upload of a new run, and the table of every case with its filters and the survey's order), **Ratings** (each
visit's judge scores and every doctor's rating), and **Access** (the two tokens, each shown once).

**Display rules.** The page changes how a record looks, never what it says; content changes belong in CDSS.
`SectionWords` names the discharge and diagnosis histories as earlier admissions and visits, marks each discharge
summary previous, and leaves ICD codes out of diagnosis lists. A section over 120 words shows its first 80 until
Show all. `StepWords` heads a step of tests with its number, and each test shows its own name.

**Client state.** The URL holds the state: the link token, the case and the session id. A loader reads everything
else when its screen shows, so a reload or a reopened link returns to the same place. `WelcomeSeen` keeps a mark per
link in local storage, under the link's first characters, which open nothing. `AdminSession` keeps the admin secret
for the browser tab in session storage.

---

## 8. lab-mcp

`cdss-upload`, the MCP server through which Claude in the lab uploads a `cdss-data.db`. It runs in a virtual
environment of its own, apart from the CDSS environment. Its one tool, `upload_data(path)`, sends the named file, or
`LAB_MCP_DATA_FILE`, with `DataSender`: the file in chunks and the upload token from `LAB_MCP_TOKEN_FILE`, over https
(or http on the same machine). Claude passes a path at most and gets back the server's account of the run; the file
and the token never pass through Claude. A token file others can read, a path that is not a `.db` file, and every
refusal of the server come back as a sentence that says what to do.

Setup, once in the lab:

```text
python -m venv ~/.venvs/cdss-lab-mcp
~/.venvs/cdss-lab-mcp/bin/pip install -e ~/CDSS-Demo-App/lab-mcp
claude mcp add cdss-upload -- ~/.venvs/cdss-lab-mcp/bin/python -m lab_mcp.upload_mcp_main \
    --config ~/CDSS-Demo-App/lab-mcp/config/lab_mcp.yaml
(umask 077; read -rs -p "Token: " T; printf '%s\n' "$T" > ~/.cdss-upload-token)
```

The same upload without Claude, in bash, the token kept off the command line:

```text
curl -fsS -X PUT -H @<(printf 'Authorization: Bearer %s\n' "$(cat ~/.cdss-upload-token)") \
    --data-binary @<path to cdss-data.db> https://<host>/api/upload
```

---

## 9. Analysis

The lab job that compares the doctors' ratings with the judge: `RatingsAnalysis.report()` loads the ratings CSV and
the judge scores of CDSS-data (`RatingsLoader`), measures agreement among the doctors and between the doctors and the
judge (`AgreementMetrics`), and writes the report (`ReportWriter`).

---

## 10. Testing Hooks

The injection points of the orchestrators, the fakes for CDSS and the stores, and the fixtures.

---

## 11. Security

How the measures of `ARCHITECTURE.md` are implemented: token generation and hashing, input validation, error bodies.
