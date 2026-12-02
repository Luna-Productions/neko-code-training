"""Order recording and refunds."""

from __future__ import annotations

from libs.ledger import Ledger
from libs.pricing import line_total_cents


class OrderService:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    def record(self, order: dict) -> int:
        amount = line_total_cents(order)
        self._ledger.append(order["id"], order["currency"], amount)
        return amount

    def refund(self, order_id: str, currency: str, amount_cents: int) -> None:
        self._ledger.append_refund(order_id, currency, amount_cents)
