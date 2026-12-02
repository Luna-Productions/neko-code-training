"""Deterministic line pricing."""

from __future__ import annotations


def line_total_cents(order: dict) -> int:
    total = sum(item["unit_cents"] * item["quantity"] for item in order["items"])
    total -= int(order.get("discount_cents", 0))
    return max(total, 0)
