"""Composition root."""

from __future__ import annotations

from core.service import NotificationService


def build_service() -> NotificationService:
    return NotificationService()
