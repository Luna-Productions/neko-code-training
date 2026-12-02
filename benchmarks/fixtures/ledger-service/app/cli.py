"""Operator-facing helpers."""

from __future__ import annotations

from libs.ledger import Ledger
from services.reporting import monthly_report


def empty_report() -> dict:
    return monthly_report(Ledger())
