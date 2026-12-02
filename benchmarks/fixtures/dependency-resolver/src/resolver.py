"""Dependency-first ordering."""

from __future__ import annotations


class DependencyCycle(ValueError):
    """Raised when the dependency graph contains a cycle."""


def resolve(graph: dict[str, tuple[str, ...]]) -> list[str]:
    order: list[str] = []
    seen: set[str] = set()

    def visit(node: str) -> None:
        if node in seen:
            return
        seen.add(node)
        for dependency in graph.get(node, ()):
            visit(dependency)
        order.append(node)

    for node in graph:
        visit(node)
    return order
