"""``DataPublisher`` — from CDSS's ``explanation.db`` to ``cdss-data.db``.

The file CDSS wrote is copied to a staging folder, completed with the run
identity and the case rows, checked, and moved into place in one step, so a
reader sees the previous file or the complete new one.
"""

import logging
import os
import shutil
from pathlib import Path

from cdss_data import CdssDataStore

from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)

# Folder under the output directory where the new file is completed.
STAGING_DIR = "staging"
# File CDSS's explanation store writes in the work directory.
SOURCE_FILENAME = "explanation.db"


class DataPublisher:
    """Completes, checks and publishes one ``cdss-data.db``."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the work directory and the output directory."""
        self._work_dir = config.work_dir
        self._output_dir = config.output_dir

    def publish(self, meta: dict[str, str],
                cases: list[dict[str, int | str]]) -> Path:
        """Publish the file; return the path of ``cdss-data.db``.

        ``meta`` is the run identity and ``cases`` one row per survey case,
        in the columns of the ``cases`` table. Raises ``ValueError`` listing
        the ``row_id`` of every case that fails the check; the published
        file then stays as it was.
        """
        store = self._stage()
        store.write_meta(meta)
        store.add_cases(cases)
        self._check(store, cases)
        published = self._output_dir / CdssDataStore.FILENAME
        os.replace(store.path, published)
        logger.info("DataPublisher: %d cases published at %s.",
                    len(cases), published)
        return published

    def _stage(self) -> CdssDataStore:
        """Copy CDSS's file to the staging folder and open it as the store."""
        source = self._work_dir / SOURCE_FILENAME
        if not source.is_file():
            raise FileNotFoundError(f"CDSS explanation store not found: {source}")
        staging = self._output_dir / STAGING_DIR
        staging.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, staging / CdssDataStore.FILENAME)
        return CdssDataStore(staging)

    @staticmethod
    def _check(store: CdssDataStore,
               cases: list[dict[str, int | str]]) -> None:
        """Every case has an explanation and a matched score on every axis.

        The axes are the ones the judge scored in this file; a file the
        judge scored on none fails for every case.
        """
        scores = store.matched_scores()
        axes = {axis for by_axis in scores.values() for axis in by_axis}
        failed: list[int] = []
        for case in cases:
            row_id = int(case["row_id"])
            episode = store.episode(row_id)
            explained = episode is not None and bool(episode["account"])
            judged = bool(axes) and set(scores.get(row_id, {})) == axes
            if not (explained and judged):
                failed.append(row_id)
        if failed:
            raise ValueError(
                f"cases without an explanation or without a judge score on "
                f"every axis: {sorted(failed)}")
