"""``UploadMcp`` — the ``cdss-upload`` MCP server: Claude names a file, the server receives it.

Claude passes a path at most. The file and the upload token go from this
machine straight to the demo's server through ``DataSender``; Claude gets
back the server's account of the run: its name, its counts, and whether it
became the active run, which names no case.
"""

import logging
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from lab_mcp.data_sender import DataSender
from lab_mcp.lab_mcp_config import LabMcpConfig
from lab_mcp.upload_error import UploadError

logger = logging.getLogger(__name__)

# Name the server is known by in Claude's MCP settings.
SERVER_NAME = "cdss-upload"
# What Claude reads about the server when it connects.
INSTRUCTIONS = (
    "Sends a cdss-data.db built by the data-builder to the CDSS demo's server, where doctors rate its cases. "
    "Never open, read or copy the file yourself: it holds patient data, and the tool sends it without it "
    "passing through you. Name only its path, or none for the data-builder's usual output."
)


class UploadMcp:
    """Serves the one tool of ``cdss-upload`` over stdio."""

    def __init__(self, config: LabMcpConfig, sender: DataSender | None = None) -> None:
        """Bind the file sent by default and the sender; tests inject a sender."""
        self._default_file = config.data_file
        self._sender = sender or DataSender(config)

    def server(self) -> MCPServer:
        """The MCP server with its tool."""
        server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS)

        @server.tool()
        def upload_data(path: str | None = None) -> dict[str, Any]:
            """Send a cdss-data.db from this machine to the demo's server.

            Give the file's path, or none for the data-builder's usual output.
            The server checks the file and keeps its run beside the earlier
            ones; it becomes the run doctors rate unless a doctor already rated
            one of its cases under another run. Returns the run's id and
            label, its number of cases and of admitted cases, the file's size,
            whether it is active, and the reason when it is not.
            """
            return self.upload(path)

        return server

    def upload(self, path: str | None) -> dict[str, Any]:
        """Send the named file, or the default one; raises ``ToolError`` with the reason it failed."""
        chosen = self._default_file if path is None else Path(path).expanduser()
        try:
            answer = self._sender.send(chosen)
        except UploadError as error:
            logger.warning("UploadMcp: %s", error)
            raise ToolError(str(error)) from None
        logger.info("UploadMcp: run %s sent.", answer.get("run_id"))
        return answer

    def run(self) -> None:
        """Serve Claude over stdio until it disconnects."""
        self.server().run(transport="stdio")
