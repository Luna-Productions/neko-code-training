"""Background worker."""

from __future__ import annotations

import threading
import time


class Worker(threading.Thread):
    def __init__(self, queue, sink) -> None:
        super().__init__(daemon=True)
        self.queue = queue
        self.sink = sink
        self.running = True

    def run(self) -> None:
        while self.running:
            try:
                item = self.queue.get()
            except IndexError:
                time.sleep(0.005)
                continue
            self.sink.write(item + "\n")
            self.sink.flush()

    def stop(self) -> None:
        self.running = False
