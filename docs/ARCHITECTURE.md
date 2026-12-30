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
database file, and the file is uploaded to the VM: with the admin's Upload button, or by Claude in the lab through
the `cdss-upload` MCP server. On a cloud VM, the demo application keeps every run it receives, serves the active one
to the doctors and the administrator, and stores the ratings. Back in the lab, the analysis compares the ratings with
the judge.

```text
LAB (GPU)                                              VM (Docker)                   BROWSER

stored CDSS run -> data-builder -> cdss-data.db -- upload --> demo application <---> doctors, administrator
                         (Upload button or cdss-upload)              |
analysis <------------- ratings CSV <-------------------------- ratings.db
```

The database tables are in `DATA_MODEL.md`, the modules and the HTTP API in `DETAILED_DESIGN.md`, and the
configuration keys in `CONFIGURATION.md`.

---

## 2. Components

| Component     | Runs in        | Responsibility                                                                   |
|---------------|----------------|----------------------------------------------------------------------------------|
| data-builder  | Lab, GPU       | Selects ED visits, rolls, explains and judges their episodes, writes CDSS-data   |
| CDSS-data     | `cdss-data.db` | Recorded cases: presentation, journey, predicted risk, explanation, judge scores |
| Backend       | VM             | Replays cases, runs the survey and the admin functions, receives and keeps runs  |
| Frontend      | Browser        | The doctor's screens on phone and PC, and the admin's screens                    |
| Ratings store | `ratings.db`   | The doctors, their lists, the ratings and the hashes of the access tokens        |
| lab-mcp       | Lab            | `cdss-upload`, the MCP server through which Claude in the lab uploads CDSS-data  |
| cdss-survey   | VM, `/mcp`     | The MCP server through which Claude counts the visits and chooses the survey     |
| Analysis      | Lab            | Joins the exported ratings with the judge scores and reports their agreement     |

### data-builder

The data-builder takes a stored run and a case count. It ranks the test-split ED visits by their number of recorded
panels and takes the fullest ones, half with a positive and half with a negative target label. The CDSS inference
component rolls each selected visit to the end of its episode, the CDSS explainer writes its explanation, and the
CDSS judge scores the case on every axis. The CDSS explanation store records the episodes and the scores under
`row_id`, the CDSS key of an ED visit. The data-builder adds the identity of the stored run and one row per case, and
the result is CDSS-data. A further build adds cases to the same file.

### Backend

The backend exposes the session contract of the CDSS inference service: start a session on a case, take one step per
request, and ask for the explanation once the episode has ended. The session id encodes the case and the number of
steps revealed, so every request is answered from CDSS-data alone.

Each doctor has a list of cases in an order of its own, and an ED visit belongs to one doctor's list. The backend
identifies a doctor by a personal link, opens the cases one by one as the doctor rates them, and stores each rating
when it is submitted. A rated case stays open, and the doctor returns to it and changes its rating. The admin
functions create and revoke links, delete a doctor with no ratings, choose each doctor's cases among the cases of
CDSS-data, show the progress of each doctor, and export the ratings as CSV.

The backend receives a new CDSS-data over HTTPS and checks it before anything changes. It keeps every run it receives
as a file of its own and never replaces or deletes one. The run it serves, the active run, is a copy of one of them. A
new run becomes active unless a doctor already rated one of its cases and the target, the journey or the explanation of
that case changed: the rating would then stand beside an explanation the doctor never saw. Such a run is kept, not
activated.

### lab-mcp

`cdss-upload` is an MCP server that Claude in the lab starts over stdio. Its one tool takes the path of a
`cdss-data.db` and sends the file to the backend's upload route with the upload token, both read from the lab's disk.
Claude names the file and gets back the run's name, its counts and whether it became active; the file's content and
the token never pass through Claude.

### Frontend

The frontend presents a case in the order a doctor meets a patient: the presentation (demographics, history, chief
complaint, triage), then the journey one step at a time, the final predicted risk, then the rating. The rating asks
about the test decisions first, then shows the explanation with its two questions: whether it is faithful to the
journey and clinically correct. Each answer is a score from 1 to 10, followed by a free-text review.

---

## 3. Flows

**Build CDSS-data**

1. The data-builder selects the ED visits from the test split of the stored run.
2. The CDSS inference component rolls each visit to the end of its episode.
3. Each episode is explained and the explanation is judged; the CDSS explanation store records both.
4. The data-builder adds the run identity and the case rows.

**Upload a run**

1. The administrator picks `cdss-data.db` on the Survey screen and presses Upload, or tells Claude in the lab to
   upload it, and `cdss-upload` sends it.
2. The backend checks the file, keeps its run, and makes it active unless one of its rated cases changed.
3. The administrator chooses the new run's cases for each doctor.

**Rate a patient**

1. The doctor opens the personal link.
2. The doctor continues with the next unrated case of the list, or returns to a rated one.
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
- **lab-mcp → Backend, MCP SDK.** `cdss-upload` calls the upload route over HTTPS and serves Claude through the MCP
  Python SDK. It runs in a virtual environment of its own in the lab, apart from the CDSS environment.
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
| MCP Python SDK                    | lab-mcp        | The `cdss-upload` server, started by Claude over stdio      |
| pytest                            | Tests          | Unit and API tests                                          |

---

## 6. Security

- **Transport.** All traffic is HTTPS, terminated by Caddy.
- **Doctor access.** A personal link carries a long random token, stored hashed and revocable per doctor. Patient
  data is served to requests that carry a valid token.
- **Administrator access.** The admin functions require a separate admin secret, held in the VM's environment.
- **Upload access.** The upload route takes the upload token or the admin secret. The upload token does nothing else;
  the administrator makes it on the Access screen, sees it once, and a new one ends the earlier one. The server keeps
  its hash alone, and pauses every upload for 15 minutes after 10 refused tries.
- **Uploaded files.** A file is checked before it is used: a SQLite file within the size limit, undamaged, without
  triggers or views, with the four tables, the run identity, and an explanation and judge scores for every case.
  Nothing on the server is replaced or deleted by an upload.
- **Claude choosing visits.** `cdss-survey` takes the Claude token alone, made on the Access screen, and answers in
  numbers and ranges, except `list`, which gives a visit's number, chief complaint and values.
- **Claude in the lab.** `cdss-upload` takes a path at most from Claude; the file and the token go from the lab's
  disk to the server, and Claude gets back counts that name no case.
- **VM.** The firewall opens ports 80 and 443. SSH uses key login from the administrator's address, and the
  deployment scripts set that address before each connection.
- **Data at rest.** `ratings.db` lives in a Docker volume, and `cdss-data.db` with the kept runs in the deployment
  folder, all outside the served folder, on the VM's encrypted disk.
- **Backup.** `ratings.db` is copied off the VM to the administrator's PC with `backup_ratings.cmd`.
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
- **Nothing replaced.** Every run received is kept, and a rated case never meets another run's explanation.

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
├── lab-mcp/                   # lab: the cdss-upload MCP server
│   ├── pyproject.toml
│   ├── config/
│   └── src/lab_mcp/
├── frontend/                  # React application in TypeScript
│   ├── package.json
│   └── src/
├── deploy/                    # Dockerfile, compose files, Caddyfile, VM scripts
└── docs/
    ├── ARCHITECTURE.md
    ├── DATA_MODEL.md
    ├── DETAILED_DESIGN.md
    └── CONFIGURATION.md
```

---

## 9. Deployment

**Lab.** The data-builder runs as one job in the CDSS environment and produces `cdss-data.db`. `cdss-upload` is
installed once in a virtual environment of its own and added to Claude's MCP servers; the upload token is saved in
`~/.cdss-upload-token`, readable by its owner alone. The commands are in section 8 of `DETAILED_DESIGN.md`.

**VM.** One Linux VM runs two containers under Docker: Caddy and the demo application. Caddy serves HTTPS on the
VM's public names and obtains their certificates itself. The data folder of the deployment folder `/srv/cdss-demo` is
mounted for the application to write: `cdss-data.db`, the kept runs in `runs/`, and uploads being checked in
`incoming/`. The application runs as user 1000, the VM's first user, who owns the folder. `ratings.db` lives on a
Docker volume. The first deployment is an Azure
`Standard_B2ats_v2` VM in `israelcentral`, reached by its Azure DNS name `<label>.<region>.cloudapp.azure.com`.

The image is built on the administrator's PC and loaded on the VM, so the VM holds no source code. The scripts are in
`deploy/` and run on the PC, with the Azure CLI signed in:

| Script                | Does                                                                               |
|-----------------------|------------------------------------------------------------------------------------|
| `vm_settings.cmd`     | The settings the scripts share: resource group, VM name, region, size, public name |
| `azure_create_vm.cmd` | Creates the VM with Docker, its public name, ports 80 and 443, and SSH for this PC |
| `deploy_to_vm.cmd`    | Builds the image, copies it with the configuration and the secret, starts the demo |
| `backup_ratings.cmd`  | Fetches a consistent copy of `ratings.db` into `ratings-backups/`                  |
| `vm_open_ssh.cmd`     | Sets the SSH firewall rule to the PC's current address; the other scripts call it  |

`deploy/.env.vm` holds the admin secret of the VM and stays out of git; the first run of `deploy_to_vm.cmd` creates
it and opens it for the password. `deploy_to_vm.cmd` sends `data/cdss-data.db` along, and the VM takes it only while
it holds no CDSS-data; after that a new run reaches the VM by upload. The script runs again for every new version of
the application; the CDSS-data, the kept runs, the ratings volume and the certificate stay.

**PC.** The same image runs locally for testing, with the same two files.
