"""``DataPublisher`` — from the combined ``explanation.db`` to ``cdss-data.db``.

The combined store becomes the new file in a staging folder, where it is
completed with the run identity and the case rows and checked. The file it
replaces is kept beside it under its own run id, and the new one is moved
into place in one step, so a reader sees the previous file or the complete
new one.
"""

import logging
import os
import shutil
from pathlib import Path
from typing import Any

from cdss_data import CdssDataStore

from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)

# Folder under the output directory where the new file is completed.
STAGING_DIR = "staging"
# Name in a backup of a file that does not name its run.
UNKNOWN_RUN = "unknown"


class DataPublisher:
    """Completes, checks and publishes one ``cdss-data.db``."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the output directory."""
        self._output_dir = config.output_dir

    def staging_dir(self) -> Path:
        """The folder the new file is completed in, created when absent."""
        staging = self._output_dir / STAGING_DIR
        staging.mkdir(parents=True, exist_ok=True)
        return staging

    def publish(self, source: Path, meta: dict[str, str],
                cases: list[dict[str, Any]]) -> Path:
        """Publish the file; return the path of ``cdss-data.db``.

        ``source`` is the combined explanation store in the staging folder,
        ``meta`` the run identity and ``cases`` one row per survey case, in
        the columns of the ``cases`` table. Any: a row holds mixed column
        values. Raises ``ValueError`` listing
        the ``row_id`` of every case that fails the check; the published
        file then stays as it was.
        """
        staging = self.staging_dir()
        os.replace(source, staging / CdssDataStore.FILENAME)
        store = CdssDataStore(staging)
        store.write_meta(meta)
        store.add_cases(cases)
        self._check(store, cases)
        self._back_up()
        published = self._output_dir / CdssDataStore.FILENAME
        os.replace(store.path, published)
        logger.info("DataPublisher: %d cases published at %s.",
                    len(cases), published)
        return published

    def _back_up(self) -> None:
        """Copy the file in place, if any, to one named after its run."""
        current = self._output_dir / CdssDataStore.FILENAME
        if not current.is_file():
            return
        run_id = CdssDataStore(self._output_dir).meta().get("run_id", UNKNOWN_RUN)
        backup = current.with_name(f"{current.stem}.{run_id}{current.suffix}")
        shutil.copy2(current, backup)
        logger.info("DataPublisher: the previous file is kept at %s.", backup)

    @staticmethod
    def _check(store: CdssDataStore,
               cases: list[dict[str, Any]]) -> None:
        """Every case has an explanation and a judge score on every axis.

        Any: a case row holds mixed column values.
        The check is ``CdssDataStore.unexplained``, the one the backend runs on
        an uploaded file; a file the judge scored on no axis fails for every case.
        """
        failed = store.unexplained([int(case["row_id"]) for case in cases])
        if failed:
            raise ValueError(
                f"cases without an explanation or without a judge score on "
                f"every axis: {failed}")
