"""``AccessKind`` — what an access token lets its holder do, besides the admin and the doctors."""

from enum import StrEnum


class AccessKind(StrEnum):
    """The kinds of access token; each kind has at most one valid token."""

    # Sends a new cdss-data.db to the server, and nothing else.
    UPLOAD = "upload"
    # Asks about the visits and chooses the survey through the cdss-survey MCP, and nothing else.
    CLAUDE = "claude"
