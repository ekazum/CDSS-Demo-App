"""``LinkToken`` — the token of a doctor's personal link: made once, stored as its hash."""

import hashlib
import secrets

# Random bytes in a token.
TOKEN_BYTES = 32


class LinkToken:
    """Makes a link token and hashes one, for the two classes that handle tokens."""

    @staticmethod
    def new() -> str:
        """A new token: ``TOKEN_BYTES`` random bytes, URL-safe."""
        return secrets.token_urlsafe(TOKEN_BYTES)

    @staticmethod
    def hashed(token: str) -> str:
        """The SHA-256 of a token, in hex: what ``ratings.db`` stores."""
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
