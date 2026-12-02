"""Interval overlap queries."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Interval:
    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError("interval start must not exceed end")


class IntervalIndex:
    def __init__(self, intervals):
        self._intervals = intervals

    def overlaps(self, point: int) -> bool:
        return any(interval.start <= point <= interval.end for interval in self._intervals)

    def overlapping(self, lo: int, hi: int) -> list[Interval]:
        if lo > hi:
            raise ValueError("query start must not exceed end")
        return [
            interval
            for interval in self._intervals
            if interval.start <= hi and interval.end >= lo
        ]
