"""Job execution built on normalised settings."""

from __future__ import annotations

from app.settings import load_settings


def effective_deadline(raw: dict) -> int:
    """Total seconds allowed, counting one retry window."""
    settings = load_settings(raw)
    return settings["timeout"] * (settings["retries"] + 1)


def describe(raw: dict) -> str:
    settings = load_settings(raw)
    suffix = " (verbose)" if settings["verbose"] else ""
    return f"timeout={settings['timeout']}s retries={settings['retries']}{suffix}"
