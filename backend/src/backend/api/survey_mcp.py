"""``SurveyMcp`` — the cdss-survey MCP server: Claude asks about the visits and chooses the survey.

Served at ``/mcp`` over MCP's streamable HTTP, stateless and with JSON
answers, so every request stands alone behind the proxy. ``McpGate`` checks
the Claude token before a request reaches it. Each tool calls
``SurveyAssistant``; ``list`` alone answers with single visits, the others
with numbers and ranges.
"""

import logging
from contextlib import AbstractAsyncContextManager
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.types import ASGIApp

from backend.models.visit_filter import VisitFilter
from backend.services.survey_assistant import MAX_LISTED, SurveyAssistant
from backend.services.visit_picker import Order

logger = logging.getLogger(__name__)

# Path of the MCP endpoint on the server.
MCP_PATH = "/mcp"
# Name the server is known by in Claude's MCP settings.
SERVER_NAME = "cdss-survey"
# What Claude reads about the server when it connects.
INSTRUCTIONS = (
    "Counts, lists and chooses the visits of the CDSS demo's doctor survey. Start with describe for the targets, the "
    "ranges and the sub-policies. count and list change nothing; list gives one row per visit, with its number and "
    "chief complaint. choose draws visits that match, and select takes the visit numbers you name, in your order: "
    "each makes them the survey every doctor rates, or adds them after it, and undo_choose puts the earlier survey "
    "back. The administrator sees the chosen visits on the admin page's Survey screen."
)
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False)
CHANGES_SURVEY = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False)


class SurveyMcp:
    """Builds the MCP server and its HTTP app around the assistant."""

    def __init__(self, assistant: SurveyAssistant) -> None:
        """Bind the assistant and build the server and its app."""
        self._assistant = assistant
        self._server = self._build()
        # The Claude token guards every request, so the Host check against DNS rebinding adds nothing.
        self._app = self._server.streamable_http_app(
            streamable_http_path=MCP_PATH, json_response=True, stateless_http=True,
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

    def app(self) -> ASGIApp:
        """The HTTP app that answers ``MCP_PATH``."""
        return self._app

    def running(self) -> AbstractAsyncContextManager[None]:
        """The context the application's lifespan holds open while it serves MCP."""
        return self._server.session_manager.run()

    def _build(self) -> MCPServer:
        """The server with its seven tools."""
        server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS)
        assistant = self._assistant

        @server.tool(annotations=READ_ONLY)
        def describe() -> dict[str, Any]:
            """The run, its visits by target and outcome, the range of each feature, the sub-policies with how many
            visits use each, how many predictions are right at 50%, and the survey now."""
            return assistant.describe()

        @server.tool(annotations=READ_ONLY)
        def count(filters: VisitFilter | None = None) -> dict[str, int]:
            """How many visits match the filters, positive and negative. Changes nothing."""
            return self._answer(lambda: assistant.count(filters or VisitFilter()))

        # Named here, since a function called list would hide the built-in type.
        @server.tool(name="list", annotations=READ_ONLY)
        def list_visits(filters: VisitFilter | None = None, limit: int = MAX_LISTED,
                        offset: int = 0) -> dict[str, Any]:
            """The visits that match the filters, one row each: visit number, target, label (1 is positive), age,
            sex, chief complaint, steps, tests, words, final risk, in survey, rated. Changes nothing.

            matching counts every match; when it is more than the rows listed, ask again with a higher offset.
            """
            return self._answer(lambda: assistant.listing(filters or VisitFilter(), limit, offset))

        @server.tool(annotations=CHANGES_SURVEY)
        def choose(how_many: int, filters: VisitFilter | None = None, half_positive: bool = False,
                   order: Order = "mixed", add: bool = False, seed: int = 0) -> dict[str, Any]:
            """Choose how_many visits that match the filters and make them the survey every doctor rates.

            half_positive takes half positive and half negative. order "mixed" draws at random and, with
            half_positive, alternates the outcomes; "fewest_words" takes the shortest presentations first.
            add puts them after the visits already in the survey instead of replacing it. Another seed draws
            another mixed choice. When too few visits match, nothing changes and the answer says how many do.
            """
            return self._answer(lambda: assistant.choose(how_many, filters or VisitFilter(), half_positive,
                                                         order, add, seed))

        @server.tool(annotations=CHANGES_SURVEY)
        def select(visits: list[int], add: bool = False) -> dict[str, Any]:
            """Make the visits of these numbers, as list shows them, the survey every doctor rates, in this order.

            add puts them after the visits already in the survey instead of replacing it. A number that is
            unknown, given twice, or already in the survey when adding changes nothing and is named.
            """
            return self._answer(lambda: assistant.select(visits, add))

        @server.tool(annotations=CHANGES_SURVEY)
        def undo_choose() -> dict[str, Any]:
            """Put back the survey as it was before the last choose or select, once."""
            return self._answer(assistant.undo)

        @server.tool(annotations=READ_ONLY)
        def survey_summary() -> dict[str, Any]:
            """The survey now: its visits by target and outcome, words, steps, how many are rated, and the doctors."""
            return assistant.survey_summary()

        return server

    @staticmethod
    def _answer(call: Any) -> Any:
        """The call's answer; a ``ValueError`` becomes the ``ToolError`` whose words reach Claude.

        Any: the call is one of the assistant's methods, whose answers differ.
        """
        try:
            return call()
        except ValueError as error:
            logger.info("SurveyMcp: %s", error)
            raise ToolError(str(error)) from None
