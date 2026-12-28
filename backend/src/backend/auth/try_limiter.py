"""``TryLimiter`` — a pause after repeated wrong tokens.

A long random token cannot be guessed, so the pause guards against a client
that keeps trying rather than against guessing. It counts the refused tries of
every client together: behind the proxy the server does not see who sent a
request.
"""

import logging
import threading
import time
from collections import deque
from collections.abc import Callable

from backend.errors.too_many_tries_error import TooManyTriesError

logger = logging.getLogger(__name__)

# Refused tries within the window after which every try is refused.
MAX_TRIES = 10
# Seconds a refused try is counted.
WINDOW_SECONDS = 900.0


class TryLimiter:
    """Counts refused tries and refuses every try while too many are recent."""

    def __init__(self, max_tries: int = MAX_TRIES, window_seconds: float = WINDOW_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """Bind the limit, the window and the clock; tests inject a clock."""
        if max_tries < 1 or window_seconds <= 0:
            raise ValueError("the limit and the window must be positive")
        self._max_tries = max_tries
        self._window = window_seconds
        self._clock = clock
        self._refused: deque[float] = deque()
        self._lock = threading.Lock()

    def check(self) -> None:
        """Pass while fewer than ``max_tries`` refused tries are recent.

        Raises ``TooManyTriesError`` otherwise.
        """
        with self._lock:
            self._forget()
            if len(self._refused) >= self._max_tries:
                raise TooManyTriesError("too many wrong tokens; try again later")

    def refused(self) -> None:
        """Count one refused try."""
        with self._lock:
            self._forget()
            self._refused.append(self._clock())
            if len(self._refused) == self._max_tries:
                logger.warning("TryLimiter: %d refused tries; refusing every try for a while.",
                               self._max_tries)

    def _forget(self) -> None:
        """Drop the refused tries older than the window."""
        oldest = self._clock() - self._window
        while self._refused and self._refused[0] < oldest:
            self._refused.popleft()
