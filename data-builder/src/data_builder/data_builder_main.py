"""Entry point of the data-builder: build ``cdss-data.db`` from finished runs.

Runs in the CDSS environment, from the root of the CDSS repository. Needs no GPU.
"""

import logging

from ai_runtime.logging import setup_logging

from data_builder.data_builder import DataBuilder
from data_builder.data_builder_config import DataBuilderConfig, parse_args

logger = logging.getLogger(__name__)


def main() -> None:
    """Set up logging, load the configuration, build and publish the file."""
    setup_logging()
    args = parse_args("CDSS data-builder — cdss-data.db from the saved explanations of finished CDSS runs.")
    config = DataBuilderConfig.from_yaml(args.config)
    path = DataBuilder(config).build()
    logger.info("cdss-data published at %s.", path)


if __name__ == "__main__":
    main()
