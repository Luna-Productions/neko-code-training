"""Package records used by the resolver fixture."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Package:
    name: str
    dependencies: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()

    def required(self, enabled: set[str]) -> tuple[str, ...]:
        values = list(self.dependencies)
        values.extend(dep for dep in self.optional if dep in enabled)
        return tuple(dict.fromkeys(values))
