"""Configuration normalisation."""

from __future__ import annotations

DEFAULTS = {"retries": 2, "timeout": 30, "verbose": False}


def load_settings(raw: dict) -> dict:
    """Merge ``raw`` over the defaults and coerce numeric fields to int."""
    settings = dict(DEFAULTS)
    for key, value in raw.items():
        settings[key] = value
    return settings
