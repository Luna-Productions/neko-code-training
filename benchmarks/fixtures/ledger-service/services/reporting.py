"""Reporting projections over the ledger."""

from __future__ import annotations

from libs.ledger import Ledger


def monthly_report(ledger: Ledger) -> dict:
    return {
        "total_cents": ledger.total_cents(),
        "by_currency": ledger.by_currency(),
    }
