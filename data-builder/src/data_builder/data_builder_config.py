"""``DataBuilderConfig`` — configuration schema of the data-builder.

Loaded once from ``data_builder.yaml`` by the entry point and passed down;
see ``CONFIGURATION.md``. ``parse_args`` is the module's only module-level
function, as in the CDSS configuration modules.
"""

import argparse
import logging
from pathlib import Path

from ai_runtime.yaml_config import YamlConfig
from pydantic import field_validator

logger = logging.getLogger(__name__)


def parse_args(description: str) -> argparse.Namespace:
    """Parse command line arguments for the data-builder entry point.

    Returns:
        argparse.Namespace with the following attributes:
            config: Path — path to data_builder.yaml
    """
    parser = argparse.ArgumentParser(description=description)
    # Required: the job runs from the root of the CDSS repository, so this
    # repository's file has no path relative to the working directory.
    parser.add_argument(
        "--config", type=Path, required=True,
        help="Data-builder configuration (data_builder.yaml).",
    )
    return parser.parse_args()


class DataBuilderConfig(YamlConfig):
    """Typed view of ``data_builder.yaml``."""

    # Record directory of the stored CDSS run the data is built from.
    DATA_BUILDER_RECORD_DIR: str

    # Cases to build, half per label (> 0, even).
    DATA_BUILDER_CASE_COUNT: int = 100

    # Seed of the order among ED visits of equal fullness.
    DATA_BUILDER_SELECTION_SEED: int = 20261129

    # Directory CDSS writes explanation.db in.
    DATA_BUILDER_WORK_DIR: str = "data/cdss_data/work"

    # Directory cdss-data.db is published in.
    DATA_BUILDER_OUTPUT_DIR: str = "data/cdss_data"

    # CDSS configuration files the evaluation of the record is built from.
    DATA_BUILDER_REWARD_CONFIG: str = "config/reward_model.yaml"
    DATA_BUILDER_COMBINER_CONFIG: str = "config/rm_combiner.yaml"
    DATA_BUILDER_FEATURES_CONFIG: str = "config/features.yaml"
    DATA_BUILDER_LLM_CONFIG: str = "config/llm.yaml"

    @field_validator("DATA_BUILDER_RECORD_DIR", "DATA_BUILDER_WORK_DIR",
                     "DATA_BUILDER_OUTPUT_DIR", "DATA_BUILDER_REWARD_CONFIG",
                     "DATA_BUILDER_COMBINER_CONFIG",
                     "DATA_BUILDER_FEATURES_CONFIG", "DATA_BUILDER_LLM_CONFIG")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("paths must be non-blank")
        return value

    @field_validator("DATA_BUILDER_CASE_COUNT")
    @classmethod
    def _positive_even(cls, value: int) -> int:
        if value < 2 or value % 2:
            raise ValueError(
                f"DATA_BUILDER_CASE_COUNT must be positive and even; got {value}")
        return value

    @property
    def record_dir(self) -> Path:
        """The record directory of the stored CDSS run."""
        return Path(self.DATA_BUILDER_RECORD_DIR)

    @property
    def work_dir(self) -> Path:
        """The directory CDSS writes ``explanation.db`` in."""
        return Path(self.DATA_BUILDER_WORK_DIR)

    @property
    def output_dir(self) -> Path:
        """The directory ``cdss-data.db`` is published in."""
        return Path(self.DATA_BUILDER_OUTPUT_DIR)

    def log_loaded(self) -> None:
        """Emit a one-line load summary."""
        logger.info(
            "DataBuilderConfig loaded: record=%s, case_count=%d, seed=%d",
            self.DATA_BUILDER_RECORD_DIR, self.DATA_BUILDER_CASE_COUNT,
            self.DATA_BUILDER_SELECTION_SEED,
        )
