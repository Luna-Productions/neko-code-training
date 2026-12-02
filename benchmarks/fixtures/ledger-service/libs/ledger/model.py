"""Ledger entry model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    order_id: str
    currency: str
    amount_cents: int
