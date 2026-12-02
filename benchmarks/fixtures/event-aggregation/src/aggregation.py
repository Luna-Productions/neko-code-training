"""Purchase totals for the monthly report."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    user: str
    kind: str
    amount_cents: int


def summarize(events) -> dict[str, int]:
    totals: dict[str, int] = {}
    for event in events:
        if event.kind != "purchase":
            continue
        total = 0
        for candidate in events:
            if candidate.kind == "purchase" and candidate.user == event.user:
                total += candidate.amount_cents
        totals[event.user] = total
    return dict(sorted(totals.items()))
