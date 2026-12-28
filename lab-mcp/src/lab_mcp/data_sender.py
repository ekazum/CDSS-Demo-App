"""``DataSender`` — one ``cdss-data.db`` sent from this machine to the demo's upload route.

The file goes from the disk straight into the request, in chunks; the token
is read from its file and goes into the request's header. Neither ever
reaches the caller: the answer is the server's account of the run, which
names no case.
"""

import json
import logging
import os
import stat
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from lab_mcp.lab_mcp_config import LabMcpConfig
from lab_mcp.upload_error import UploadError

logger = logging.getLogger(__name__)

# Address of the upload route on the server.
UPLOAD_PATH = "/api/upload"
# Bytes read from the file per chunk of the request.
CHUNK_BYTES = 1024 * 1024
# Ending a CDSS-data file has.
DATA_SUFFIX = ".db"
# Permission bits that let anyone but the owner read or write a file.
OTHERS_BITS = stat.S_IRWXG | stat.S_IRWXO
# What the server's refusals mean for the person in the lab, by HTTP status.
REFUSALS = {
    401: "the server refused the upload token: make a new one on the admin's Access screen and save it in {token_file}",
    429: "the server pauses uploads after too many wrong tokens: {detail}",
}


class DataSender:
    """Sends a CDSS-data file to the server with the upload token."""

    def __init__(self, config: LabMcpConfig) -> None:
        """Bind the server's address, the token file and the time limit."""
        self._url = config.LAB_MCP_SERVER_URL + UPLOAD_PATH
        self._token_file = config.token_file
        self._timeout = config.LAB_MCP_TIMEOUT_SECONDS

    def send(self, path: Path) -> dict[str, Any]:
        """Send the file at ``path``; return the server's answer: the run, its counts, and whether it is active.

        Raises ``UploadError`` for a file that is not a CDSS-data file, a
        token file that is missing or open to others, a server that cannot be
        reached, and every refusal of the server. Any: the answer is JSON.
        """
        size = self._checked_size(path)
        request = urllib.request.Request(
            self._url, method="PUT", data=self._chunks(path),
            headers={"Authorization": f"Bearer {self._token()}",
                     "Content-Type": "application/octet-stream",
                     "Content-Length": str(size)})
        logger.info("DataSender: sending %s, %d bytes, to %s.", path.name, size, self._url)
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as answer:
                return json.loads(answer.read())
        except urllib.error.HTTPError as error:
            raise UploadError(self._refusal(error)) from None
        except (urllib.error.URLError, OSError) as error:
            raise UploadError(f"the server at {self._url} could not be reached: {error}") from None

    @staticmethod
    def _checked_size(path: Path) -> int:
        """The size of a file that can be a CDSS-data file; raises ``UploadError`` for any other."""
        if path.suffix != DATA_SUFFIX:
            raise UploadError(f"{path.name} is not a {DATA_SUFFIX} file")
        if not path.is_file():
            raise UploadError(f"there is no file at {path}")
        return path.stat().st_size

    def _token(self) -> str:
        """The upload token, from a file that its owner alone can read."""
        if not self._token_file.is_file():
            raise UploadError(
                f"there is no upload token at {self._token_file}: make one on the admin's Access screen "
                f"and save it there")
        if os.name == "posix" and self._token_file.stat().st_mode & OTHERS_BITS:
            raise UploadError(
                f"{self._token_file} can be read by other users: run chmod 600 {self._token_file}")
        token = self._token_file.read_text(encoding="utf-8").strip()
        if not token:
            raise UploadError(f"{self._token_file} is empty: save the upload token in it")
        return token

    @staticmethod
    def _chunks(path: Path) -> Iterator[bytes]:
        """The file's bytes, a chunk at a time."""
        with path.open("rb") as file:
            while chunk := file.read(CHUNK_BYTES):
                yield chunk

    def _refusal(self, error: urllib.error.HTTPError) -> str:
        """The server's refusal as a sentence: its own words, or what the status means."""
        try:
            detail = json.loads(error.read()).get("detail")
        except (ValueError, AttributeError, OSError):
            detail = None
        if isinstance(detail, list):
            detail = "; ".join(str(problem) for problem in detail)
        template = REFUSALS.get(error.code)
        if template is not None:
            return template.format(token_file=self._token_file, detail=detail or "try again later")
        return f"the server refused the upload (HTTP {error.code}): {detail or error.reason}"
