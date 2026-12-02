"""Build a resolver graph from package records."""

from __future__ import annotations

from src.model import Package


def build_graph(packages: list[Package], enabled: set[str] | None = None) -> dict[str, tuple[str, ...]]:
    enabled = enabled or set()
    return {package.name: package.required(enabled) for package in packages}
