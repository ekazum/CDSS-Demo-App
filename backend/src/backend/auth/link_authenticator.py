"""``LinkAuthenticator`` — from a personal link token to its doctor, the admin check and the upload check.

A doctor's link carries a long random token, sent on every call as
``Authorization: Bearer <token>``. The token is looked up by its SHA-256
hash among the doctors with a valid link. The admin routes take the admin
secret the same way. The upload route takes the upload token, looked up by
its hash among the access tokens, or the admin secret, which the admin's
upload button sends.
"""

import hmac
import logging
from typing import Annotated

from fastapi import Header

from backend.auth.access_kind import AccessKind
from backend.auth.link_token import LinkToken
from backend.auth.try_limiter import TryLimiter
from backend.backend_config import ADMIN_SECRET_ENV, BackendConfig
from backend.errors.unauthorized_error import UnauthorizedError
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)

# Scheme of the Authorization header, compared in lower case.
BEARER_SCHEME = "bearer"


class LinkAuthenticator:
    """Resolves the bearer token of a request to its doctor, and checks the admin secret and the access tokens."""

    def __init__(self, config: BackendConfig, ratings: RatingsStore,
                 upload_tries: TryLimiter | None = None, claude_tries: TryLimiter | None = None) -> None:
        """Bind the admin secret, the ratings store, where the doctors and tokens are, and a pause per access kind."""
        self._admin_secret = config.admin_secret
        self._ratings = ratings
        self._upload_tries = upload_tries or TryLimiter()
        self._claude_tries = claude_tries or TryLimiter()
        if self._admin_secret is None:
            logger.warning("LinkAuthenticator: no %s set; the admin routes answer 401.",
                           ADMIN_SECRET_ENV)

    def doctor_id(
        self, authorization: Annotated[str | None, Header()] = None,
    ) -> int:
        """The ``doctor_id`` of the request's link token.

        The dependency of every doctor route. Raises ``UnauthorizedError``
        when the token is missing, unknown or revoked.
        """
        token = self._bearer(authorization)
        doctor_id = (None if token is None
                     else self._ratings.doctor_id(LinkToken.hashed(token)))
        if doctor_id is None:
            logger.warning("LinkAuthenticator: a doctor request refused.")
            raise UnauthorizedError("this personal link is not valid")
        return doctor_id

    def check_admin(
        self, authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        """Pass for a request that carries the admin secret.

        The dependency of every admin route. Raises ``UnauthorizedError``
        when the secret is missing or wrong, and for every request while no
        admin secret is set.
        """
        value = self._bearer(authorization)
        if value is None or not self._is_admin(value):
            logger.warning("LinkAuthenticator: an admin request refused.")
            raise UnauthorizedError("the admin secret is missing or wrong")

    def check_upload(
        self, authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        """Pass for a request that carries the valid upload token or the admin secret.

        The dependency of the upload route: the lab sends the upload token,
        the admin's Survey screen the admin secret. Raises
        ``UnauthorizedError`` when neither is sent, and ``TooManyTriesError``
        for every request while too many tries were refused lately.
        """
        token = self._bearer(authorization)
        if token is not None and self._is_admin(token):
            return
        self._check_access(AccessKind.UPLOAD, self._upload_tries, token)

    def check_claude(self, authorization: str | None) -> None:
        """Pass for a request that carries the valid Claude token.

        The check of the cdss-survey MCP. Raises ``UnauthorizedError`` for
        any other value, the admin secret too, and ``TooManyTriesError`` for
        every request while too many tries were refused lately.
        """
        self._check_access(AccessKind.CLAUDE, self._claude_tries, self._bearer(authorization))

    def _check_access(self, kind: AccessKind, tries: TryLimiter, token: str | None) -> None:
        """Pass for the valid token of ``kind``; count a refused try against ``tries``."""
        tries.check()
        found = None if token is None else self._ratings.access_kind(LinkToken.hashed(token))
        if found != kind:
            tries.refused()
            logger.warning("LinkAuthenticator: a %s request refused.", kind)
            raise UnauthorizedError(f"the {kind} token is missing or wrong")

    def _is_admin(self, value: str) -> bool:
        """Whether ``value`` is the admin secret, compared in constant time; never while none is set."""
        return self._admin_secret is not None and hmac.compare_digest(
            value.encode("utf-8"), self._admin_secret.encode("utf-8"))

    @staticmethod
    def _bearer(authorization: str | None) -> str | None:
        """The value after ``Bearer`` in the header; ``None`` for a missing or malformed header."""
        scheme, _, value = (authorization or "").partition(" ")
        value = value.strip()
        return value if scheme.lower() == BEARER_SCHEME and value else None
