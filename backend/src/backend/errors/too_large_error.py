"""``TooLargeError`` — an upload larger than the server takes."""


class TooLargeError(ValueError):
    """An uploaded file over ``BACKEND_UPLOAD_MAX_MB``; answered as 413."""
