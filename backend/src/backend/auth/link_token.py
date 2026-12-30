"""``LinkToken`` — the token of a doctor's personal link or of an access: made once, stored as its hash."""

import hashlib
import secrets

# Random bytes in an access token.
TOKEN_BYTES = 32
# Characters of a doctor's token: letters and digits without the lookalikes 0, O, 1, I and l, so that a link can be
# typed, and no chat or mail program cuts a sign off its end.
LINK_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
# Length of a doctor's token: about 70 random bits.
LINK_LENGTH = 12


class LinkToken:
    """Makes a token and hashes one, for the two classes that handle tokens."""

    @staticmethod
    def new() -> str:
        """A new access token: ``TOKEN_BYTES`` random bytes, URL-safe."""
        return secrets.token_urlsafe(TOKEN_BYTES)

    @staticmethod
    def for_link() -> str:
        """A new token of a doctor's link: ``LINK_LENGTH`` random characters of ``LINK_ALPHABET``."""
        return "".join(secrets.choice(LINK_ALPHABET) for _ in range(LINK_LENGTH))

    @staticmethod
    def hashed(token: str) -> str:
        """The SHA-256 of a token, in hex: what ``ratings.db`` stores."""
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
