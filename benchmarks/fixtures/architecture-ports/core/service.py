"""Notification service."""

from __future__ import annotations

from adapters.email import EmailSender
from core.entities import Notification


class NotificationService:
    def __init__(self) -> None:
        self._sender = EmailSender()

    def send(self, notification: Notification) -> str:
        return self._sender.send(notification.recipient, notification.subject, notification.body)
