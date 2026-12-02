"""A small TTL cache used by the session worker."""

from __future__ import annotations

import time
from typing import Callable


class TTLCache:
    def __init__(
        self,
        capacity: int,
        ttl_s: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if ttl_s <= 0:
            raise ValueError("ttl must be positive")
        self._capacity = capacity
        self._ttl_s = ttl_s
        self._clock = clock
        self._items: dict[str, tuple[float, object]] = {}

    def put(self, key: str, value: object) -> None:
        self._items[key] = (self._clock() + self._ttl_s, value)

    def get(self, key: str) -> object | None:
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at <= self._clock():
            return None
        return value

    def prune(self) -> int:
        now = self._clock()
        expired = [
            key
            for key, (expires_at, _) in self._items.items()
            if expires_at <= now
        ]
        for key in expired:
            del self._items[key]
        return len(expired)

    def __len__(self) -> int:
        return len(self._items)
