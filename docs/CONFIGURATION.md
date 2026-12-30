# CDSS-Demo-App Configuration

## Table of Contents

1. [Loading](#1-loading)
2. [Backend](#2-backend)
3. [data-builder](#3-data-builder)
4. [lab-mcp](#4-lab-mcp)
5. [Environment](#5-environment)
6. [VM Scripts](#6-vm-scripts)

---

## 1. Loading

A YAML file holds one mapping of keys to values. A key left out takes its default, and a file holds only keys its
class declares. Relative paths start at the directory the component is started in.

---

## 2. Backend

`BackendConfig`, read from the file `--config` names, `backend/config/backend.yaml` by default.

| Key                     | Type    | Default         | Meaning                                                  |
|-------------------------|---------|-----------------|----------------------------------------------------------|
| `BACKEND_HOST`          | text    | `127.0.0.1`     | Address the server listens on; non-blank                 |
| `BACKEND_PORT`          | integer | `8010`          | TCP port, 1 to 65535                                     |
| `BACKEND_DATA_DIR`      | path    | `data`          | Folder of `cdss-data.db` and of the kept runs; non-blank |
| `BACKEND_RATINGS_DIR`   | path    | `ratings`       | Folder of `ratings.db`, created when absent; non-blank   |
| `BACKEND_STATIC_DIR`    | path    | `frontend/dist` | Folder of the built frontend; non-blank                  |
| `BACKEND_API_DOCS`      | boolean | `false`         | Serves the API description; `backend.yaml` sets `true`   |
| `BACKEND_UPLOAD_MAX_MB` | integer | `200`           | Largest uploaded `cdss-data.db`, 1 to 2000 MB            |

Without an `index.html` in `BACKEND_STATIC_DIR` the backend serves the API alone.

### Container

The image carries `deploy/backend.container.yaml` and starts with it. The port is the same in both files; the
other keys differ:

| Key                   | `backend.yaml`  | `backend.container.yaml`                         |
|-----------------------|-----------------|--------------------------------------------------|
| `BACKEND_HOST`        | `127.0.0.1`     | `0.0.0.0`, every interface of the container      |
| `BACKEND_DATA_DIR`    | `data`          | `/data/cdss`, the CDSS-data mount                |
| `BACKEND_RATINGS_DIR` | `ratings`       | `/data/ratings`, the ratings mount               |
| `BACKEND_STATIC_DIR`  | `frontend/dist` | `/app/frontend/dist`, the build inside the image |
| `BACKEND_API_DOCS`    | `true`          | `false`                                          |

---

## 3. data-builder

`DataBuilderConfig`, read from the file `--config` names; the argument is required. `data_builder.yaml` is a template
whose `DATA_BUILDER_RECORD_DIR` takes the id of a run. Every path is non-blank.

| Key                            | Type    | Default                    | Meaning                                  |
|--------------------------------|---------|----------------------------|------------------------------------------|
| `DATA_BUILDER_RECORD_DIR`      | path    | required                   | Record directory of the stored CDSS run  |
| `DATA_BUILDER_CASE_COUNT`      | integer | `100`                      | Cases, half per label; even, at least 2  |
| `DATA_BUILDER_SELECTION_SEED`  | integer | `20261129`                 | Seed of the order of equally full visits |
| `DATA_BUILDER_WORK_DIR`        | path    | `data/cdss_data/work`      | Folder CDSS writes `explanation.db` in   |
| `DATA_BUILDER_OUTPUT_DIR`      | path    | `data/cdss_data`           | Folder of the published `cdss-data.db`   |
| `DATA_BUILDER_REWARD_CONFIG`   | path    | `config/reward_model.yaml` | CDSS reward model configuration          |
| `DATA_BUILDER_COMBINER_CONFIG` | path    | `config/rm_combiner.yaml`  | CDSS reward combiner configuration       |
| `DATA_BUILDER_FEATURES_CONFIG` | path    | `config/features.yaml`     | CDSS features configuration              |
| `DATA_BUILDER_LLM_CONFIG`      | path    | `config/llm.yaml`          | CDSS LLM configuration                   |

---

## 4. lab-mcp

`LabMcpConfig`, read from the file `--config` names, `lab-mcp/config/lab_mcp.yaml` by default; `claude mcp add`
names it in full. A path starting with `~` is in the home folder of the user who runs Claude. A key the class does
not declare stops the load.

| Key                       | Type    | Default                   | Meaning                                        |
|---------------------------|---------|---------------------------|------------------------------------------------|
| `LAB_MCP_SERVER_URL`      | text    | the VM's address          | The server: `https`, or `http` on this machine |
| `LAB_MCP_TOKEN_FILE`      | path    | `~/.cdss-upload-token`    | The upload token, readable by its owner alone  |
| `LAB_MCP_DATA_FILE`       | path    | the data-builder's output | The file sent when Claude names none           |
| `LAB_MCP_TIMEOUT_SECONDS` | integer | `600`                     | Seconds an upload may take, 1 to 3600          |

The address is `https://cdss-demo-hrs.israelcentral.cloudapp.azure.com`, the VM's public name, and the data file
`~/github/CDSS/data/cdss_data/cdss-data.db`, where the data-builder publishes in the CDSS repository.

---

## 5. Environment

| Key                      | Type | Default | Meaning                                  |
|--------------------------|------|---------|------------------------------------------|
| `CDSS_DEMO_ADMIN_SECRET` | text | none    | The admin secret; at least 16 characters |

An empty value counts as unset. `deploy/compose.yaml` reads the variable from `deploy/.env`, and a backend started
outside Docker reads it from its shell. The VM's file is in section 9 of `ARCHITECTURE.md`.

---

## 6. VM Scripts

`deploy/vm_settings.cmd`, called by the deployment scripts. The values are set in the file itself.

| Key            | Type | Default               | Meaning                                                      |
|----------------|------|-----------------------|--------------------------------------------------------------|
| `VM_GROUP`     | text | `cdss-demo`           | Resource group of everything the scripts create              |
| `VM_NAME`      | text | `cdss-demo`           | Name of the VM; its address and firewall are named after it  |
| `VM_LOCATION`  | text | `israelcentral`       | Azure region of the VM, one the subscription allows          |
| `VM_SIZE`      | text | `Standard_B2ats_v2`   | Size of the VM, one the subscription may create there        |
| `VM_IMAGE`     | text | `Ubuntu2404`          | Operating system image                                       |
| `VM_USER`      | text | `azureuser`           | Admin user; `vm-cloud-init.yaml` names the same one          |
| `VM_DNS_LABEL` | text | `cdss-demo-hrs`       | First part of the public name, free in the region            |
| `VM_SHORT_HOST`| text | `cdss-survey.us.to`   | A second, shorter public name, at FreeDNS; empty for none    |
| `VM_HOST`      | text | from label and region | The public name; Caddy receives both as `CDSS_DEMO_HOST`     |
| `VM_DIR`       | text | `/srv/cdss-demo`      | Deployment folder; `vm-cloud-init.yaml` creates the same one |
