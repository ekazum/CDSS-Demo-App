# CDSS-Demo-App Architecture

## Table of Contents

1. [Overview](#1-overview)
2. [Components](#2-components)
3. [Flows](#3-flows)
4. [Dependencies](#4-dependencies)
5. [Technology Stack](#5-technology-stack)
6. [Security](#6-security)
7. [Design Principles](#7-design-principles)
8. [Directory Structure](#8-directory-structure)
9. [Deployment](#9-deployment)

---

## 1. Overview

CDSS-Demo-App replays recorded patient journeys of the CDSS acquisition agent in a browser and collects doctors'
ratings of the agent's test decisions and of its explanations. The ratings are compared with the scores of the LLM
judge. A journey is one emergency department (ED) visit: the agent orders tests step by step and predicts hospital
admission.

The system spans three places. In the lab, the data-builder turns one stored CDSS run into CDSS-data, a single
database file. On a cloud VM, the demo application serves CDSS-data to the doctors and the administrator and stores
the ratings. Back in the lab, the analysis compares the ratings with the judge.

```text
LAB (GPU)                                     VM (Docker)                          BROWSER

stored CDSS run -> data-builder -> cdss-data.db -> demo application <-----------> doctors, administrator
                                                        |
analysis <------------- ratings CSV <-------------- ratings.db
```

The database tables are in `DATA_MODEL.md`, the modules and the HTTP API in `DETAILED_DESIGN.md`, and the
configuration keys in `CONFIGURATION.md`.

---

## 2. Components

| Component     | Runs in        | Responsibility                                                                   |
|---------------|----------------|----------------------------------------------------------------------------------|
| data-builder  | Lab, GPU       | Selects ED visits, rolls, explains and judges their episodes, writes CDSS-data   |
| CDSS-data     | `cdss-data.db` | Recorded cases: presentation, journey, predicted risk, explanation, judge scores |
| Backend       | VM             | Replays cases, runs the survey and the admin functions, owns the ratings store   |
| Frontend      | Browser        | The home, patient, journey and rating screens, on phone and PC                   |
| Ratings store | `ratings.db`   | The doctors, the survey's cases and the ratings                                  |
| Analysis      | Lab            | Joins the exported ratings with the judge scores and reports their agreement     |

### data-builder

The data-builder takes a stored run and a case count. It ranks the test-split ED visits by their number of recorded
panels and takes the fullest ones, half with a positive and half with a negative target label. The CDSS inference
component rolls each selected visit to the end of its episode, the CDSS explainer writes its explanation, and the
CDSS judge scores the explanation on every axis. The CDSS explanation store records the episodes and the scores under
`row_id`, the CDSS key of an ED visit. The data-builder adds the identity of the stored run and one row per case, and
the result is CDSS-data. A further build adds cases to the same file.

### Backend

The backend exposes the session contract of the CDSS inference service: start a session on a case, take one step per
request, and ask for the explanation once the episode has ended. The session id encodes the case and the number of
steps revealed, so every request is answered from CDSS-data alone.

The survey is one list of cases in one order, the same for every doctor. The backend identifies a doctor by a
personal link, opens the cases one by one as the doctor rates them, and stores each rating when it is submitted. A
rated case stays open, and the doctor returns to it and changes its rating. The admin functions create and revoke
links, choose the survey's cases among the cases of CDSS-data, show the progress of each doctor, and export the
ratings as CSV.

### Frontend

The frontend presents a case in the order a doctor meets a patient: the presentation (demographics, history, chief
complaint, triage), then the journey one step at a time with the predicted risk, then the rating. The rating asks
about the test decisions first, then shows the explanation with its three questions: whether it is faithful to the
journey, clinically correct, and complete. Each answer is a score from 1 to 10, followed by a free-text review.

---

## 3. Flows

**Build CDSS-data**

1. The data-builder selects the ED visits from the test split of the stored run.
2. The CDSS inference component rolls each visit to the end of its episode.
3. Each episode is explained and the explanation is judged; the CDSS explanation store records both.
4. The data-builder adds the run identity and the case rows, and `cdss-data.db` is copied to the VM.

**Rate a patient**

1. The doctor opens the personal link.
2. The doctor continues with the next unrated case of the survey, or returns to a rated one.
3. The patient presentation is shown, then the journey step by step.
4. The doctor rates the test decisions, reads the explanation and rates it.
5. Submitting stores the rating and leads to the next case.

**Resume**

The doctor reopens the personal link on any device and continues with the next unrated case.

**Analyse**

1. The administrator downloads the ratings CSV.
2. The analysis joins it with the judge scores in CDSS-data by `row_id`.
3. Agreement among the doctors and between the doctors and the judge is reported by rank.

---

## 4. Dependencies

Each Python component is its own package with its own declared dependencies. The shared `cdss-data` package holds
the CDSS-data store, one class on ai-runtime's `SqliteStore`.

- **data-builder → CDSS, `cdss-data`.** One adapter module calls the CDSS inference component for the episodes, the
  CDSS explainer for the explanations, the CDSS judge for the scores and the CDSS explanation store to record them.
  The data-builder runs inside the CDSS environment and adds the run identity and the case rows through the shared
  package.
- **Backend → `cdss-data`, ai-runtime.** The backend reads CDSS-data through the shared package and owns the ratings
  store, a second `SqliteStore`.
- **Frontend → Backend.** The frontend's types are generated from the backend's API schema.
- **Analysis → `cdss-data`.** The analysis reads the judge scores through the shared package and the ratings from
  the CSV.
- **`cdss-data` → ai-runtime.** The workspace pins the ai-runtime version CDSS runs on.

CDSS-data is the single interface between the lab and the VM.

---

## 5. Technology Stack

| Technology                        | Used by        | Role                                                        |
|-----------------------------------|----------------|-------------------------------------------------------------|
| Python                            | All but the UI | Language of the data-builder, the backend and the analysis  |
| uv workspace                      | Repository     | One package per Python component, with its own dependencies |
| CDSS environment                  | data-builder   | The trained policy, the explainer and the judge             |
| FastAPI, pydantic                 | Backend        | HTTP API; the models define the API schema                  |
| SQLite                            | Both stores    | One portable file per store                                 |
| ai-runtime                        | Both stores    | `SqliteStore`, the base class of both store classes         |
| TypeScript, React, Tailwind, Vite | Frontend       | Screens, routing and styling; the backend serves the build  |
| `openapi-typescript`              | Frontend       | API types generated from the backend's schema               |
| Docker                            | Deployment     | One image of backend and frontend, identical everywhere     |
| Caddy                             | Deployment     | HTTPS termination with automatic certificates               |
| pytest                            | Tests          | Unit and API tests                                          |

---

## 6. Security

- **Transport.** All traffic is HTTPS, terminated by Caddy.
- **Doctor access.** A personal link carries a long random token, stored hashed and revocable per doctor. Patient
  data is served to requests that carry a valid token.
- **Administrator access.** The admin functions require a separate admin secret, held in the VM's environment.
- **VM.** The firewall opens ports 80 and 443. SSH uses key login from the administrator's address.
- **Data at rest.** Both database files live in Docker volumes outside the served folder, on the VM's encrypted disk.
- **Backup.** `ratings.db` is copied off the VM on a schedule.
- **Identifiers.** A case is identified by `row_id`, the de-identified ED stay id of MIMIC-IV-ED. It is the only
  patient identifier in CDSS-data and in the ratings.
- **Data use.** CDSS-data holds MIMIC-IV content, so each doctor holds PhysioNet credentials before receiving a link.

---

## 7. Design Principles

- **One-way dependency.** The data-builder depends on CDSS; every other component depends on CDSS-data.
- **Recorded journeys.** The application shows each episode, explanation and score exactly as the lab produced them.
- **Stateless serving.** Every request is answered from the two database files.
- **Attributable, resumable ratings.** Each rating carries its doctor and its case and is stored on submission.
- **Cloud agnostic.** One Docker image and two files run alike on a PC, a lab server and any cloud VM.
- **One key.** `row_id` identifies an ED visit in CDSS, in CDSS-data, in the ratings and in the analysis.
- **CDSS's own format.** CDSS-data is the CDSS explanation store with two tables added, so CDSS code writes it.

---

## 8. Directory Structure

```text
CDSS-Demo-App/
├── pyproject.toml             # uv workspace of the Python components, ai-runtime pin
├── cdss-data/                 # shared package: the CDSS-data store
│   ├── pyproject.toml
│   ├── src/cdss_data/
│   └── tests/
├── data-builder/              # lab: selection and the CDSS adapter
│   ├── pyproject.toml
│   ├── config/
│   ├── src/data_builder/
│   └── tests/
├── backend/                   # FastAPI application: sessions, survey, admin, ratings store
│   ├── pyproject.toml
│   ├── config/
│   ├── src/backend/
│   └── tests/
├── analysis/                  # agreement of the ratings with the judge
│   ├── pyproject.toml
│   ├── src/analysis/
│   └── tests/
├── frontend/                  # React application in TypeScript
│   ├── package.json
│   └── src/
├── deploy/                    # Dockerfile, compose file, Caddyfile
└── docs/
    ├── ARCHITECTURE.md
    ├── DATA_MODEL.md
    ├── DETAILED_DESIGN.md
    └── CONFIGURATION.md
```

---

## 9. Deployment

**Lab.** The data-builder runs as one job in the CDSS environment and produces `cdss-data.db`.

**VM.** One Linux VM runs two containers under Docker: Caddy and the demo application. `cdss-data.db` is mounted
read-only, and `ratings.db` lives on a Docker volume. The first deployment is an Azure `Standard_B1s` VM, reached by
its Azure DNS name `<label>.<region>.cloudapp.azure.com`.

**PC.** The same image runs locally for testing, with the same two files.
