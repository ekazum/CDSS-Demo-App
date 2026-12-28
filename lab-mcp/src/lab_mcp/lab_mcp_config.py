"""``LabMcpConfig`` — configuration schema of the lab's MCP servers.

Loaded once from ``lab_mcp.yaml`` by the entry point and passed down; see
``CONFIGURATION.md``. The package is installed in a virtual environment of
its own in the lab, apart from the CDSS environment, so it reads YAML with
PyYAML and pydantic rather than with ai-runtime. ``parse_args`` is the
module's only module-level function, as in the other configuration modules.
"""

import argparse
import logging
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

logger = logging.getLogger(__name__)

# Hosts an upload may reach over plain http: this machine alone.
LOCAL_HOSTS = ("127.0.0.1", "localhost")


def parse_args(description: str) -> argparse.Namespace:
    """Parse command line arguments for an entry point of the lab's MCP servers.

    Returns:
        argparse.Namespace with the following attributes:
            config: Path — path to lab_mcp.yaml
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--config", type=Path, default=Path("lab-mcp/config/lab_mcp.yaml"),
        help="Configuration of the lab's MCP servers (default lab-mcp/config/lab_mcp.yaml).",
    )
    return parser.parse_args()


class LabMcpConfig(BaseModel):
    """Typed view of ``lab_mcp.yaml``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Address of the demo's server; https, except for a server on this machine.
    LAB_MCP_SERVER_URL: str = "https://cdss-demo-hrs.israelcentral.cloudapp.azure.com"

    # File holding the upload token; readable by its owner alone.
    LAB_MCP_TOKEN_FILE: str = "~/.cdss-upload-token"

    # File the upload sends when Claude names none.
    LAB_MCP_DATA_FILE: str = "~/github/CDSS/data/cdss_data/cdss-data.db"

    # Seconds an upload may take before it is given up (1-3600).
    LAB_MCP_TIMEOUT_SECONDS: int = 600

    @classmethod
    def from_yaml(cls, path: Path) -> "LabMcpConfig":
        """Load the configuration from a YAML file; a key it leaves out keeps its default."""
        with path.open(encoding="utf-8") as file:
            values = yaml.safe_load(file) or {}
        config = cls(**values)
        logger.info("LabMcpConfig loaded: server %s.", config.LAB_MCP_SERVER_URL)
        return config

    @field_validator("LAB_MCP_SERVER_URL")
    @classmethod
    def _secure_url(cls, value: str) -> str:
        parts = urlsplit(value)
        local = parts.scheme == "http" and parts.hostname in LOCAL_HOSTS
        if not (parts.scheme == "https" or local) or not parts.hostname:
            raise ValueError("LAB_MCP_SERVER_URL must be an https address, or http on this machine")
        return value.rstrip("/")

    @field_validator("LAB_MCP_TOKEN_FILE", "LAB_MCP_DATA_FILE")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the files must be non-blank")
        return value

    @field_validator("LAB_MCP_TIMEOUT_SECONDS")
    @classmethod
    def _valid_timeout(cls, value: int) -> int:
        if not 1 <= value <= 3600:
            raise ValueError(f"LAB_MCP_TIMEOUT_SECONDS must be 1-3600; got {value}")
        return value

    @property
    def token_file(self) -> Path:
        """The file holding the upload token."""
        return Path(self.LAB_MCP_TOKEN_FILE).expanduser()

    @property
    def data_file(self) -> Path:
        """The file sent when Claude names none."""
        return Path(self.LAB_MCP_DATA_FILE).expanduser()
