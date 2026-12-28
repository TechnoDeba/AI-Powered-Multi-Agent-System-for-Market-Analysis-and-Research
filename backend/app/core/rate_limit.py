"""Protection against password guessing (Module 10).

Counts recent attempts per key (an email address or a network address) in
memory. That is enough for one server process. With several processes each one
counts for itself, so the real limit is higher; a shared store such as Redis
would be the next step then.
"""

import math
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, status

MAX_KEYS = 10_000  # forget expired keys once there are this many, so memory stays small


class AttemptLimiter:
    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _recent(self, key: str) -> deque[float]:
        attempts = self._attempts[key]
        while attempts and attempts[0] <= self._clock() - self.window:
            attempts.popleft()
        if not attempts:
            del self._attempts[key]
        return attempts

    def seconds_to_wait(self, key: str) -> int:
        """0 = go ahead."""
        with self._lock:
            attempts = self._recent(key)
            if len(attempts) < self.limit:
                return 0
            return max(1, math.ceil(attempts[0] + self.window - self._clock()))

    def add(self, key: str) -> None:
        with self._lock:
            if len(self._attempts) >= MAX_KEYS:
                for old in list(self._attempts):
                    self._recent(old)
            self._recent(key)
            self._attempts[key].append(self._clock())

    def forget(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._attempts.clear()


def stop_if_blocked(*checks: tuple[AttemptLimiter, str]) -> None:
    wait = max(limiter.seconds_to_wait(key) for limiter, key in checks)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many attempts. Please try again in {math.ceil(wait / 60)} minute(s).",
            headers={"Retry-After": str(wait)},
        )


WINDOW = 5 * 60
failed_logins_per_email = AttemptLimiter(8, WINDOW)
# Higher, because a class room or an office shares one address.
failed_logins_per_address = AttemptLimiter(40, WINDOW)
registrations_per_address = AttemptLimiter(30, 60 * 60)
ALL_LIMITERS = (failed_logins_per_email, failed_logins_per_address, registrations_per_address)
