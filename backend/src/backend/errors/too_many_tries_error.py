"""``TooManyTriesError`` — a pause after too many refused tokens."""


class TooManyTriesError(PermissionError):
    """Requests refused for a while after repeated wrong tokens; answered as 429."""
