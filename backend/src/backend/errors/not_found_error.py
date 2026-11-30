"""``NotFoundError`` — a request names something the application does not hold."""


class NotFoundError(LookupError):
    """An unknown case, session or rating; answered as 404."""
