"""Service lifecycle."""

from __future__ import annotations

from src.queue import WorkQueue
from src.worker import Worker


class Service:
    def __init__(self, path: str) -> None:
        self.queue = WorkQueue()
        self.sink = open(path, "w", encoding="utf-8")
        self.worker = Worker(self.queue, self.sink)
        self.worker.start()

    def submit(self, item: str) -> None:
        self.queue.put(item)

    def shutdown(self) -> None:
        self.worker.stop()
        self.queue.close()
        self.sink.close()
