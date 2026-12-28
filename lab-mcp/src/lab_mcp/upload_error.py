"""``UploadError`` — an upload that did not reach the server or that the server refused."""


class UploadError(RuntimeError):
    """Why an upload failed, in a sentence Claude can pass on; it never holds the file's content or the token."""
