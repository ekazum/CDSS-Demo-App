"""``RunArchive`` — every CDSS-data the server received, one file per run, and the active one.

The files sit in the ``runs`` folder of the CDSS-data directory as
``<run_id>.db``; none is ever replaced or deleted. The active run is a copy
of one of them at ``cdss-data.db``, put in place in one step, so a reader sees
the previous file or the complete new one. ``CdssDataStore`` opens a
connection per call, so the next request reads the new file.
"""

import logging
import os
import re
import shutil
from pathlib import Path

from cdss_data import CdssDataStore

logger = logging.getLogger(__name__)

# Folder of the CDSS-data directory that keeps a file per run.
RUNS_DIR = "runs"
# Ending of a run's file.
RUN_SUFFIX = ".db"
# Ending of a file while it is copied, before it takes its name.
PART_SUFFIX = ".part"
# A run id that names a file: letters, digits, dot, dash and underscore, starting with a letter or digit.
RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


class RunArchive:
    """Keeps a file per run and puts one of them in place as the active CDSS-data."""

    def __init__(self, data_dir: Path) -> None:
        """Bind the CDSS-data directory; the runs folder is made on the first file kept."""
        self._data_dir = data_dir
        self._runs_dir = data_dir / RUNS_DIR

    @staticmethod
    def valid_name(run_id: str) -> bool:
        """Whether ``run_id`` can name a run's file."""
        return RUN_ID_PATTERN.fullmatch(run_id) is not None

    def holds(self, run_id: str) -> bool:
        """Whether the archive keeps a file of ``run_id``."""
        return self._run_file(run_id).is_file()

    def keep(self, source: Path, run_id: str) -> None:
        """Keep a copy of ``source`` as the file of ``run_id``.

        Raises ``ValueError`` for a run id that names no file and for a run
        the archive already keeps.
        """
        target = self._run_file(run_id)
        if target.exists():
            raise ValueError(f"run {run_id} is already kept")
        self._runs_dir.mkdir(parents=True, exist_ok=True)
        self._copy(source, target)
        logger.info("RunArchive: run %s kept.", run_id)

    def activate(self, run_id: str) -> None:
        """Put the file of ``run_id`` in place as the active CDSS-data.

        Raises ``FileNotFoundError`` for a run the archive does not keep.
        """
        source = self._run_file(run_id)
        if not source.is_file():
            raise FileNotFoundError(f"run {run_id} is not kept")
        self._copy(source, self._data_dir / CdssDataStore.FILENAME)
        logger.info("RunArchive: run %s is the active CDSS-data.", run_id)

    def _run_file(self, run_id: str) -> Path:
        """The file of ``run_id``; raises ``ValueError`` for a run id that names no file."""
        if not self.valid_name(run_id):
            raise ValueError(f"the run id {run_id!r} cannot name a file")
        return self._runs_dir / f"{run_id}{RUN_SUFFIX}"

    @staticmethod
    def _copy(source: Path, target: Path) -> None:
        """Copy ``source`` to ``target`` in one step: written beside it, flushed, then renamed."""
        part = target.with_name(target.name + PART_SUFFIX)
        shutil.copyfile(source, part)
        with part.open("rb+") as file:
            os.fsync(file.fileno())
        os.replace(part, target)
