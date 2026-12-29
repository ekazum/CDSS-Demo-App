"""``DataUploader`` — a new ``cdss-data.db`` received, checked, kept, and made active when that is safe.

One upload runs at a time. The file is written to a folder of its own under
``incoming``, checked as it arrived (``CdssDataFile``), then opened as the
store and checked case by case (``CdssDataStore.unexplained``). A run the
server already keeps is refused, so a file never replaces another. The
active run is kept before anything else changes.

A rating names its case by ``row_id`` alone. When a doctor already rated a
case of the new run, the new run becomes active only when that case has the
same target, journey and explanation in it as in the active run; else it is
kept but does not become active, so no rating is ever shown beside an
explanation the doctor did not see.
"""

import asyncio
import logging
import shutil
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

from cdss_data import CdssDataFile, CdssDataStore
from starlette.concurrency import run_in_threadpool

from backend.backend_config import BackendConfig
from backend.errors.conflict_error import ConflictError
from backend.errors.invalid_upload_error import InvalidUploadError
from backend.errors.too_large_error import TooLargeError
from backend.models.upload_view import UploadView
from backend.store.ratings_store import RatingsStore
from backend.store.run_archive import RunArchive

logger = logging.getLogger(__name__)

# Folder of the CDSS-data directory where an upload is written and checked.
INCOMING_DIR = "incoming"
# The columns of an episode a doctor rates: the journey and the explanation.
RATED_PARTS = ("snapshot", "account")


class DataUploader:
    """Receives, checks and keeps an uploaded CDSS-data, and makes it active when that is safe."""

    def __init__(self, config: BackendConfig, data: CdssDataStore, ratings: RatingsStore,
                 archive: RunArchive | None = None) -> None:
        """Bind the size limit, the active CDSS-data, the ratings and the archive of runs."""
        self._max_bytes = config.upload_max_bytes
        self._incoming = config.data_dir / INCOMING_DIR
        self._data = data
        self._ratings = ratings
        self._archive = archive or RunArchive(config.data_dir)
        self._busy = asyncio.Lock()

    async def receive(self, chunks: AsyncIterator[bytes]) -> UploadView:
        """Receive one file from ``chunks``; return its run and whether it became active.

        Raises ``ConflictError`` while another upload runs and for a run the
        server already keeps, ``TooLargeError`` for a file over the limit, and
        ``InvalidUploadError`` for a file that cannot serve as CDSS-data.
        Whatever is raised, the server keeps the runs it had and the active
        run stays.
        """
        if self._busy.locked():
            raise ConflictError("another upload is running; try again when it ends")
        async with self._busy:
            folder = self._incoming / uuid.uuid4().hex
            folder.mkdir(parents=True)
            try:
                path = folder / CdssDataStore.FILENAME
                size = await self._write(chunks, path)
                return await run_in_threadpool(self._store, path, size)
            finally:
                shutil.rmtree(folder, ignore_errors=True)

    async def _write(self, chunks: AsyncIterator[bytes], path: Path) -> int:
        """Write the chunks to ``path``; return the size. Stops at the limit."""
        size = 0
        with path.open("wb") as file:
            async for chunk in chunks:
                size += len(chunk)
                if size > self._max_bytes:
                    raise TooLargeError(
                        f"the file is larger than {self._max_bytes // (1024 * 1024)} MB")
                file.write(chunk)
        if size == 0:
            raise InvalidUploadError(["the request held no file"])
        return size

    def _store(self, path: Path, size: int) -> UploadView:
        """Check the received file, keep it, and make it active when no rating would change its explanation."""
        problems = CdssDataFile.problems(path)
        if problems:
            raise InvalidUploadError(problems)
        upload = CdssDataStore(path.parent)
        meta = upload.meta()
        cases = upload.cases()
        row_ids = [int(case["row_id"]) for case in cases]
        unexplained = upload.unexplained(row_ids)
        if unexplained:
            raise InvalidUploadError([
                f"{len(unexplained)} of {len(row_ids)} cases lack an explanation "
                f"or a judge score on every axis"])
        run_id = meta["run_id"]
        if not RunArchive.valid_name(run_id):
            raise InvalidUploadError([f"the run id {run_id!r} cannot name a file"])
        active_run = self._data.meta()["run_id"]
        if run_id == active_run or self._archive.holds(run_id):
            raise ConflictError(f"run {run_id} is already on the server")
        self._keep_active(active_run)
        self._archive.keep(path, run_id)
        rated = {rating.row_id for rating in self._ratings.ratings()}
        mixed = self._changed(upload, sorted(rated.intersection(row_ids)))
        reason = None
        if mixed:
            reason = (f"{mixed} of its cases already have ratings, given under another journey or "
                      f"explanation; the run is kept, and run {active_run} stays active")
        else:
            self._archive.activate(run_id)
        logger.info("DataUploader: run %s received, %d bytes, %d cases, %s.",
                    run_id, size, len(row_ids), "active" if reason is None else "kept")
        return UploadView(
            run_id=run_id,
            run_label=str(meta["run_label"]),
            visits=len(row_ids),
            positive=sum(int(case["label"]) == 1 for case in cases),
            size_bytes=size,
            active=reason is None,
            reason=reason,
        )

    def _changed(self, upload: CdssDataStore, row_ids: list[int]) -> int:
        """How many of these rated cases differ in the upload from the active run, or are not in the active run."""
        now = {int(case["row_id"]): case.get("target") for case in self._data.cases()}
        new = {int(case["row_id"]): case.get("target") for case in upload.cases()}
        changed = 0
        for row_id in row_ids:
            before, after = self._data.episode(row_id), upload.episode(row_id)
            same = (before is not None and after is not None and now.get(row_id) == new.get(row_id)
                    and all(before[part] == after[part] for part in RATED_PARTS))
            changed += not same
        return changed

    def _keep_active(self, active_run: str) -> None:
        """Keep the active CDSS-data in the archive before another run comes in, once.

        Raises ``ConflictError`` when its run id names no file, since it
        could not be kept.
        """
        if not RunArchive.valid_name(active_run):
            raise ConflictError(
                f"the active run {active_run!r} cannot be kept under its id; nothing was changed")
        if not self._archive.holds(active_run):
            self._archive.keep(self._data.path, active_run)
