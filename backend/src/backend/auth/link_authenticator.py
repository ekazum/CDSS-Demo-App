"""``LinkAuthenticator`` — from a personal link token to its doctor, and the admin check.

A doctor's link carries a long random token, sent on every call as
``Authorization: Bearer <token>``. The token is looked up by its SHA-256
hash among the doctors with a valid link. The admin routes take the admin
secret the same way.
"""

import hmac
import logging
from typing import Annotated

from fastapi import Header

from backend.auth.link_token import LinkToken
from backend.backend_config import ADMIN_SECRET_ENV, BackendConfig
from backend.errors.unauthorized_error import UnauthorizedError
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)

# Scheme of the Authorization header, compared in lower case.
BEARER_SCHEME = "bearer"


class LinkAuthenticator:
    """Resolves the bearer token of a request to its doctor, and checks the admin secret."""

    def __init__(self, config: BackendConfig, ratings: RatingsStore) -> None:
        """Bind the admin secret and the ratings store, where the doctors are."""
        self._admin_secret = config.admin_secret
        self._ratings = ratings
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
        if (self._admin_secret is None or value is None
                or not hmac.compare_digest(value.encode("utf-8"),
                                           self._admin_secret.encode("utf-8"))):
            logger.warning("LinkAuthenticator: an admin request refused.")
            raise UnauthorizedError("the admin secret is missing or wrong")

    @staticmethod
    def _bearer(authorization: str | None) -> str | None:
        """The value after ``Bearer`` in the header; ``None`` for a missing or malformed header."""
        scheme, _, value = (authorization or "").partition(" ")
        value = value.strip()
        return value if scheme.lower() == BEARER_SCHEME and value else None
