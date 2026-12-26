# The demo application image: the backend, serving the built frontend.

# Stage 1: the frontend, built to static files.
FROM node:22-slim AS frontend

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# Stage 2: the backend.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# git fetches ai-runtime from its GitHub tag; uv installs the workspace.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

WORKDIR /app

# The uv workspace: the root pyproject.toml names every member, so each is present.
# uv.lock pins every package, so each build installs the same versions.
COPY pyproject.toml uv.lock ./
COPY cdss-data ./cdss-data
COPY data-builder ./data-builder
COPY lab-mcp ./lab-mcp
COPY analysis ./analysis
COPY backend ./backend
RUN uv sync --package backend --no-dev --locked

COPY deploy/backend.container.yaml ./deploy/backend.container.yaml
COPY --from=frontend /frontend/dist ./frontend/dist

# The application runs as an unprivileged user, number 1000 like the VM's first user, who owns the deployment
# folder, so an upload can write to the CDSS-data folder mounted from it. It owns both data folders, so a new
# Docker volume mounted there is writable by it.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data/cdss /data/ratings \
    && chown app:app /data/cdss /data/ratings
USER app

EXPOSE 8010
CMD ["/app/.venv/bin/python", "-m", "backend.backend_main", "--config", "deploy/backend.container.yaml"]
