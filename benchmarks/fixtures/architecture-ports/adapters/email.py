"""Email adapter."""

from __future__ import annotations


class EmailSender:
    def send(self, recipient: str, subject: str, body: str) -> str:
        return f"email:{recipient}:{subject}:{body}"
