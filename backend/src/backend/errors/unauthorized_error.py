"""``UnauthorizedError`` — a request without a valid link token or admin secret."""


class UnauthorizedError(PermissionError):
    """A missing, unknown or revoked link token, or a missing or wrong admin secret.

    Answered as 401.
    """
