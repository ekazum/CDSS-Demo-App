"""Entry point of the ``cdss-upload`` MCP server, which Claude starts over stdio.

    python -m lab_mcp.upload_mcp_main --config <path to lab_mcp.yaml>

The log goes to stderr: stdout carries the MCP messages.
"""

import logging

from lab_mcp.lab_mcp_config import LabMcpConfig, parse_args
from lab_mcp.upload_mcp import UploadMcp

logger = logging.getLogger(__name__)


def main() -> None:
    """Set up logging to stderr, load the configuration, and serve until Claude disconnects."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = parse_args("cdss-upload — sends a cdss-data.db from the lab to the demo's server.")
    UploadMcp(LabMcpConfig.from_yaml(args.config)).run()


if __name__ == "__main__":
    main()
