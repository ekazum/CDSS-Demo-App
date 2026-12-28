"""``McpGate`` — the Claude-token check in front of the cdss-survey MCP app.

The MCP app is plain ASGI, outside FastAPI's dependencies, so the gate reads
the ``Authorization`` header itself and answers a refusal as the API does:
401 with ``WWW-Authenticate: Bearer``, or 429 during a pause.
"""

import logging

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.auth.link_authenticator import LinkAuthenticator
from backend.errors.too_many_tries_error import TooManyTriesError
from backend.errors.unauthorized_error import UnauthorizedError

logger = logging.getLogger(__name__)


class McpGate:
    """Lets a request with the valid Claude token through to the MCP app."""

    def __init__(self, app: ASGIApp, authenticator: LinkAuthenticator) -> None:
        """Bind the MCP app and the authenticator."""
        self._app = app
        self._authenticator = authenticator

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check an HTTP request's token, then pass it on, or answer the refusal."""
        if scope["type"] == "http":
            header = dict(scope["headers"]).get(b"authorization")
            try:
                self._authenticator.check_claude(None if header is None else header.decode("latin-1"))
            except UnauthorizedError as error:
                await JSONResponse({"detail": str(error)}, status_code=401,
                                   headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
                return
            except TooManyTriesError as error:
                await JSONResponse({"detail": str(error)}, status_code=429)(scope, receive, send)
                return
        await self._app(scope, receive, send)
