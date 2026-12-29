"""``DataBuilderConfig`` — configuration schema of the data-builder.

Loaded once from ``data_builder.yaml`` by the entry point and passed down;
see ``CONFIGURATION.md``. ``parse_args`` is the module's only module-level
function, as in the CDSS configuration modules.
"""

import argparse
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Self

from ai_runtime.yaml_config import YamlConfig
from pydantic import field_validator, model_validator

logger = logging.getLogger(__name__)

# A run id the backend can keep a file under.
RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
# Part of a configured run id that stands for the time of the build, and how the time is written.
TIME_PLACEHOLDER = "{time}"
TIME_FORMAT = "%Y%m%d_%H%M%S"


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

    # Finished CDSS runs to combine: target label column -> record directory (>= 1).
    DATA_BUILDER_RUNS: dict[str, str]

    # Survey records to add, real journeys and controls: target of DATA_BUILDER_RUNS -> directory.
    DATA_BUILDER_SURVEYS: dict[str, str] = {}

    # Run id of the combined file (1-100 letters, digits, dots, underscores, hyphens);
    # "{time}" becomes the time the configuration is loaded, so every build has its own id.
    DATA_BUILDER_RUN_ID: str

    # Directory cdss-data.db is published in.
    DATA_BUILDER_OUTPUT_DIR: str = "data/cdss_data"

    # CDSS LLM configuration the explanations were written with.
    DATA_BUILDER_LLM_CONFIG: str = "config/llm.yaml"

    @field_validator("DATA_BUILDER_RUNS")
    @classmethod
    def _named_runs(cls, value: dict[str, str]) -> dict[str, str]:
        if not value or not all(path.strip() for path in value.values()):
            raise ValueError(
                f"DATA_BUILDER_RUNS needs at least one target, each with a record directory; got {value}")
        return value

    @model_validator(mode="after")
    def _surveys_of_the_runs(self) -> Self:
        surveys = self.DATA_BUILDER_SURVEYS
        if not surveys.keys() <= self.DATA_BUILDER_RUNS.keys() or not all(path.strip() for path in surveys.values()):
            raise ValueError(
                f"DATA_BUILDER_SURVEYS needs targets of DATA_BUILDER_RUNS, each with a directory; got {surveys}")
        return self

    @field_validator("DATA_BUILDER_RUN_ID")
    @classmethod
    def _names_a_file(cls, value: str) -> str:
        value = value.replace(TIME_PLACEHOLDER, datetime.now().strftime(TIME_FORMAT))
        if RUN_ID_PATTERN.fullmatch(value) is None:
            raise ValueError(f"DATA_BUILDER_RUN_ID cannot name a file: {value!r}")
        return value

    @field_validator("DATA_BUILDER_OUTPUT_DIR", "DATA_BUILDER_LLM_CONFIG")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("paths must be non-blank")
        return value

    @property
    def record_dirs(self) -> dict[str, Path]:
        """The record directory of each target's run, in the configured order."""
        return {target: Path(path) for target, path in self.DATA_BUILDER_RUNS.items()}

    @property
    def survey_dirs(self) -> dict[str, Path]:
        """The survey directory of each target that has one."""
        return {target: Path(path) for target, path in self.DATA_BUILDER_SURVEYS.items()}

    @property
    def output_dir(self) -> Path:
        """The directory ``cdss-data.db`` is published in."""
        return Path(self.DATA_BUILDER_OUTPUT_DIR)

    def log_loaded(self) -> None:
        """Emit a one-line load summary."""
        logger.info(
            "DataBuilderConfig loaded: run_id=%s, targets=%s, surveys=%s, output=%s",
            self.DATA_BUILDER_RUN_ID, list(self.DATA_BUILDER_RUNS), list(self.DATA_BUILDER_SURVEYS),
            self.DATA_BUILDER_OUTPUT_DIR,
        )
