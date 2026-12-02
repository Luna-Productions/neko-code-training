"""Work queue used by the worker."""

from __future__ import annotations


class WorkQueue:
    def __init__(self) -> None:
        self._items: list[str] = []
        self.closed = False

    def put(self, item: str) -> None:
        if self.closed:
            raise RuntimeError("queue closed")
        self._items.append(item)

    def get(self) -> str:
        if not self._items:
            raise IndexError("empty")
        return self._items.pop(0)

    def close(self) -> None:
        self.closed = True
        self._items.clear()
