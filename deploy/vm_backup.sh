#!/bin/sh
# Writes a consistent copy of ratings.db beside this script, as ratings-backup.db.
# Runs on the VM in /srv/cdss-demo; backup_ratings.cmd calls it and fetches the copy.
set -eu
cd "$(dirname "$0")"

# SQLite's own backup, taken inside the application container, is whole even while a rating is being saved.
docker compose exec -T app /app/.venv/bin/python - <<'PYTHON'
import sqlite3

source = sqlite3.connect("/data/ratings/ratings.db")
target = sqlite3.connect("/tmp/ratings-backup.db")
with target:
    source.backup(target)
target.close()
source.close()
PYTHON

docker compose cp app:/tmp/ratings-backup.db ratings-backup.db
