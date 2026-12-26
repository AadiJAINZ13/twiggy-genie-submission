"""Non-queuing admission for a single async web worker."""
import os
from contextlib import contextmanager
from fastapi import HTTPException


def configured_limit(name, default, maximum):
    raw = os.getenv(name, str(default))
    try:
        n = int(raw)
    except ValueError:
        raise RuntimeError(f"{name} must be an integer between 1 and {maximum}") from None
    if not 1 <= n <= maximum:
        raise RuntimeError(f"{name} must be between 1 and {maximum}")
    return n


class Admission:
    """All calls must run on the same event loop; no await in reserve/release."""
    def __init__(self, capacity):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("Positive integer capacity required")
        self.capacity = capacity
        self.active = 0
        self.peak = 0

    @contextmanager
    def reserve(self, occupied=0):
        if self.active + occupied >= self.capacity:
            raise HTTPException(429, "Server busy. Wait a few seconds and retry manually.",
                                headers={"Retry-After": "3"})
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            yield
        finally:
            self.active -= 1
