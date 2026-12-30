"""``SurveyMcp`` — the cdss-survey MCP server: Claude asks about the visits and chooses each doctor's list.

Served at ``/mcp`` over MCP's streamable HTTP, stateless and with JSON
answers, so every request stands alone behind the proxy. ``McpGate`` checks
the Claude token before a request reaches it. Each tool calls
``SurveyAssistant``; ``list``, ``show`` and ``explanations`` answer with
single visits, the others with numbers and ranges.
"""

import logging
from contextlib import AbstractAsyncContextManager
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.types import ASGIApp

from backend.errors.conflict_error import ConflictError
from backend.errors.not_found_error import NotFoundError
from backend.models.case_kind import KindChoice
from backend.models.visit_filter import VisitFilter
from backend.services.survey_assistant import EXPLAINED_AT_ONCE, MAX_LISTED, SurveyAssistant
from backend.services.visit_picker import Order

logger = logging.getLogger(__name__)

# Path of the MCP endpoint on the server.
MCP_PATH = "/mcp"
# Name the server is known by in Claude's MCP settings.
SERVER_NAME = "cdss-survey"
# What Claude reads about the server when it connects.
INSTRUCTIONS = (
    "Counts, lists and chooses the visits of the CDSS demo's doctor survey. Each doctor has a list of visits, in an "
    "order of its own; a patient visit belongs to one doctor alone. Start with describe for the doctors, the targets, "
    "the kinds, the ranges and the sub-policies. count and list change nothing; list gives one row per visit, with "
    "its number and chief complaint, show gives one visit in full, "
    "and explanations gives the explanations of many visits. "
    "choose draws visits that match, and select takes the visit numbers you name, in your order: "
    "each makes them the list of the doctor you name, or adds them after it, and undo_choose puts that doctor's "
    "earlier list back. The administrator sees the lists on the admin page's Survey screen."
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
        """The server with its nine tools. A doctor is given by name or by number."""
        server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS)
        assistant = self._assistant

        @server.tool(annotations=READ_ONLY)
        def describe() -> dict[str, Any]:
            """The run, its visits by target, outcome and kind, the range of each feature, the sub-policies with
            how many visits use each, how many predictions are right at 50%, and the doctors with their lists."""
            return assistant.describe()

        @server.tool(annotations=READ_ONLY)
        def count(filters: VisitFilter | None = None, doctor: int | str | None = None) -> dict[str, int]:
            """How many visits match the filters, positive and negative; with a doctor, only visits that can still
            be added to that doctor's list. Changes nothing."""
            return self._answer(lambda: assistant.count(filters or VisitFilter(), doctor))

        # Named here, since a function called list would hide the built-in type.
        @server.tool(name="list", annotations=READ_ONLY)
        def list_visits(filters: VisitFilter | None = None, limit: int = MAX_LISTED,
                        offset: int = 0, doctor: int | str | None = None) -> dict[str, Any]:
            """The visits that match the filters, one row each: visit number, target, kind, control_type (for a
            control), label (1 is positive), age, sex, chief complaint, steps, tests, words, final risk, in survey,
            the doctor who has it, rated. With a doctor, only visits that can still be added to that doctor's list.
            Changes nothing.

            matching counts every match; when it is more than the rows listed, ask again with a higher offset.
            """
            return self._answer(lambda: assistant.listing(filters or VisitFilter(), limit, offset, doctor))

        @server.tool(annotations=READ_ONLY)
        def show(visit: int) -> dict[str, Any]:
            """One visit in full, by its number as list shows it: the values list gives, the presentation, every
            step of the journey with its tests and results, and the explanation. Changes nothing."""
            return self._answer(lambda: assistant.show(visit))

        @server.tool(annotations=READ_ONLY)
        def explanations(filters: VisitFilter | None = None, doctor: int | str | None = None,
                         limit: int = EXPLAINED_AT_ONCE, offset: int = 0) -> dict[str, Any]:
            """Only the explanation texts: visit number, kind and explanation, of many visits in one call. Of the
            visits that match the filters, or, with a doctor, of the visits in that doctor's list, in its order;
            with both, of those in the list that match. Changes nothing.

            matching counts every match; when it is more than the visits listed, ask again with a higher offset.
            """
            return self._answer(lambda: assistant.explanations(filters or VisitFilter(), doctor, limit, offset))

        @server.tool(annotations=CHANGES_SURVEY)
        def choose(doctor: int | str, how_many: int | None = None, kinds: dict[KindChoice, int] | None = None,
                   filters: VisitFilter | None = None, half_positive: bool = False,
                   order: Order = "mixed", add: bool = False, seed: int = 0) -> dict[str, Any]:
            """Choose visits that match the filters and make them the list of the doctor, given by name or number.

            Give how_many visits, or kinds, the number of each kind, such as {"agent": 7, "real": 2, "control": 1}.
            In kinds, "control" takes controls of either type, and "other_tests" (another patient's tests) or
            "reversed" (the tests in the reversed order) controls of that type.
            Visits another doctor has are never taken, nor one patient visit twice. half_positive, with how_many,
            takes half positive and half negative. order "mixed" draws at random and mixes the kinds or the
            outcomes; "fewest_words" takes the shortest presentations first. add puts them after the visits
            already in the doctor's list instead of replacing it. Another seed draws another mixed choice. When
            too few visits match, nothing changes and the answer says how many do.
            """
            return self._answer(lambda: assistant.choose(doctor, how_many, kinds, filters or VisitFilter(),
                                                         half_positive, order, add, seed))

        @server.tool(annotations=CHANGES_SURVEY)
        def select(doctor: int | str, visits: list[int], add: bool = False) -> dict[str, Any]:
            """Make the visits of these numbers, as list shows them, the list of the doctor, in this order.

            add puts them after the visits already in the doctor's list instead of replacing it. A number that is
            unknown, given twice, already in the list when adding, or of a visit another doctor has changes
            nothing and is named.
            """
            return self._answer(lambda: assistant.select(doctor, visits, add))

        @server.tool(annotations=CHANGES_SURVEY)
        def undo_choose(doctor: int | str) -> dict[str, Any]:
            """Put back the doctor's list as it was before the last choose or select for that doctor, once."""
            return self._answer(lambda: assistant.undo(doctor))

        @server.tool(annotations=READ_ONLY)
        def survey_summary(doctor: int | str | None = None) -> dict[str, Any]:
            """The lists now: visits by target, kind and outcome, words, steps and how many are rated; of one
            doctor, or of all together with a line for each doctor."""
            return self._answer(lambda: assistant.survey_summary(doctor))

        return server

    @staticmethod
    def _answer(call: Any) -> Any:
        """The call's answer; a refusal becomes the ``ToolError`` whose words reach Claude.

        Any: the call is one of the assistant's methods, whose answers differ.
        """
        try:
            return call()
        except (ValueError, ConflictError, NotFoundError) as error:
            logger.info("SurveyMcp: %s", error)
            raise ToolError(str(error)) from None
