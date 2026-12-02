"""In-memory adapter used by tests and local development."""

from __future__ import annotations


class MemorySender:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str, str]] = []

    def send(self, recipient: str, subject: str, body: str) -> str:
        self.messages.append((recipient, subject, body))
        return f"memory:{recipient}:{subject}:{body}"
