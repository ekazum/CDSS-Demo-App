"""``BackendConfig`` — configuration schema of the backend.

Loaded once from ``backend.yaml`` by the entry point and passed down; see
``CONFIGURATION.md``. ``parse_args`` is the module's only module-level
function, as in the CDSS configuration modules.
"""

import argparse
import logging
import os
from pathlib import Path

from ai_runtime.yaml_config import YamlConfig
from pydantic import field_validator

logger = logging.getLogger(__name__)

# Environment variable holding the admin secret; a secret stays out of backend.yaml.
ADMIN_SECRET_ENV = "CDSS_DEMO_ADMIN_SECRET"
# Fewest characters an admin secret may hold.
MIN_ADMIN_SECRET_LENGTH = 16


def parse_args(description: str) -> argparse.Namespace:
    """Parse command line arguments for the backend entry point.

    Returns:
        argparse.Namespace with the following attributes:
            config: Path — path to backend.yaml
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--config", type=Path, default=Path("backend/config/backend.yaml"),
        help="Backend configuration (default backend/config/backend.yaml).",
    )
    return parser.parse_args()


class BackendConfig(YamlConfig):
    """Typed view of ``backend.yaml``."""

    # Address the application listens on.
    BACKEND_HOST: str = "127.0.0.1"

    # TCP port the application listens on (1-65535).
    BACKEND_PORT: int = 8010

    # Directory holding cdss-data.db.
    BACKEND_DATA_DIR: str = "data"

    # Directory holding ratings.db; created with the file when absent.
    BACKEND_RATINGS_DIR: str = "ratings"

    # Directory of the built frontend: index.html and its assets.
    BACKEND_STATIC_DIR: str = "frontend/dist"

    # Whether the application serves its API description: /openapi.json, /docs and /redoc.
    BACKEND_API_DOCS: bool = False

    # Largest cdss-data.db an upload may send, in megabytes (1-2000).
    BACKEND_UPLOAD_MAX_MB: int = 200

    @field_validator("BACKEND_HOST", "BACKEND_DATA_DIR", "BACKEND_RATINGS_DIR",
                     "BACKEND_STATIC_DIR")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the host and the directories must be non-blank")
        return value

    @field_validator("BACKEND_PORT")
    @classmethod
    def _valid_port(cls, value: int) -> int:
        if not 1 <= value <= 65535:
            raise ValueError(f"BACKEND_PORT must be 1-65535; got {value}")
        return value

    @field_validator("BACKEND_UPLOAD_MAX_MB")
    @classmethod
    def _valid_upload_size(cls, value: int) -> int:
        if not 1 <= value <= 2000:
            raise ValueError(f"BACKEND_UPLOAD_MAX_MB must be 1-2000; got {value}")
        return value

    @property
    def data_dir(self) -> Path:
        """The directory holding ``cdss-data.db``."""
        return Path(self.BACKEND_DATA_DIR)

    @property
    def ratings_dir(self) -> Path:
        """The directory holding ``ratings.db``."""
        return Path(self.BACKEND_RATINGS_DIR)

    @property
    def static_dir(self) -> Path:
        """The directory of the built frontend."""
        return Path(self.BACKEND_STATIC_DIR)

    @property
    def upload_max_bytes(self) -> int:
        """The largest upload, in bytes."""
        return self.BACKEND_UPLOAD_MAX_MB * 1024 * 1024

    @property
    def admin_secret(self) -> str | None:
        """The admin secret, read from the environment; ``None`` when none is set.

        Raises ``ValueError`` for a secret shorter than ``MIN_ADMIN_SECRET_LENGTH``.
        """
        secret = os.environ.get(ADMIN_SECRET_ENV) or None
        if secret is not None and len(secret) < MIN_ADMIN_SECRET_LENGTH:
            raise ValueError(
                f"{ADMIN_SECRET_ENV} must hold at least {MIN_ADMIN_SECRET_LENGTH} characters")
        return secret

    def log_loaded(self) -> None:
        """Emit a one-line load summary."""
        logger.info(
            "BackendConfig loaded: %s:%d, data=%s, ratings=%s",
            self.BACKEND_HOST, self.BACKEND_PORT,
            self.BACKEND_DATA_DIR, self.BACKEND_RATINGS_DIR,
        )
