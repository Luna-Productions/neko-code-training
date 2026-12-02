"""Append-only ledger with derived totals."""

from __future__ import annotations

from libs.ledger.model import Entry


class Ledger:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._total_cents = 0
        self._by_currency: dict[str, int] = {}

    def append(self, order_id: str, currency: str, amount_cents: int) -> None:
        entry = Entry(order_id, currency, amount_cents)
        self._entries.append(entry)
        self._total_cents += amount_cents
        self._by_currency[currency] = self._by_currency.get(currency, 0) + amount_cents

    def append_refund(self, order_id: str, currency: str, amount_cents: int) -> None:
        entry = Entry(order_id, currency, -amount_cents)
        self._entries.append(entry)
        self._total_cents -= amount_cents

    def total_cents(self) -> int:
        return self._total_cents

    def by_currency(self) -> dict[str, int]:
        return dict(self._by_currency)
