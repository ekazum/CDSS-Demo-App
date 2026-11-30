"""Entry point of the backend: serve the demo application.

One process serves the application, the single writer of ``ratings.db``.
"""

import logging

import uvicorn
from ai_runtime.logging import setup_logging

from backend.backend_app import BackendApp
from backend.backend_config import BackendConfig, parse_args


def main() -> None:
    """Set up logging, load the configuration, serve the application."""
    setup_logging()
    # One line per request is noise at INFO; the application logs what matters.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    args = parse_args("CDSS demo application — recorded journeys and the survey.")
    config = BackendConfig.from_yaml(args.config)
    # log_config=None leaves the server on the root logger setup_logging
    # configured, so its lines carry the same format as the application's.
    uvicorn.run(BackendApp(config).create(), host=config.BACKEND_HOST,
                port=config.BACKEND_PORT, log_config=None)


if __name__ == "__main__":
    main()
