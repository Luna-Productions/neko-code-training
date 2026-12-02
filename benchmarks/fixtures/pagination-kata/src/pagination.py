"""Page splitting for the API layer."""

from __future__ import annotations

from typing import Sequence


def paginate(items: Sequence, page_size: int) -> list[list]:
    """Split ``items`` into consecutive pages of at most ``page_size``.

    A trailing page shorter than ``page_size`` is included.
    """
    if page_size <= 0:
        raise ValueError("page_size must be positive")

    pages: list[list] = []
    start = 0
    page_count = len(items) // page_size
    for _ in range(page_count):
        pages.append(list(items[start : start + page_size]))
        start += page_size
    return pages


def page_for_index(index: int, page_size: int) -> int:
    """Zero-based page number that contains ``index``."""
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    if index < 0:
        raise ValueError("index must be non-negative")
    return index // page_size
