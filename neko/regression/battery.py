"""The capability regression battery: definition and coverage.

The battery answers "did the model forget?" rather than "did it improve?".
Its target is 5 tasks per capability (55 total). Slots are explicit, so a
missing task is visible in the coverage report instead of silently absent.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from neko import paths

CAPABILITIES = (
    "repo_comprehension",
    "cross_repo_context",
    "architecture",
    "dependency_analysis",
    "interoperability",
    "debugging_root_cause",
    "understand_before_modify",
    "research_documentation",
    "planning_decision",
    "multi_language",
    "calibration",
)


@dataclass
class Coverage:
    capability: str
    implemented: list[str]
    planned: int
    target: int

    @property
    def complete(self) -> bool:
        return len(self.implemented) >= self.target

    def to_dict(self) -> dict:
        return {
            "capability": self.capability,
            "implemented": len(self.implemented),
            "planned": self.planned,
            "target": self.target,
            "complete": self.complete,
            "task_ids": self.implemented,
        }


def load(path: Path | None = None) -> dict:
    return json.loads((path or paths.REGRESSION_BATTERY).read_text(encoding="utf-8"))


def coverage(battery: dict | None = None) -> tuple[list[Coverage], list[str], list[str]]:
    battery = battery or load()
    target = int(battery.get("target_per_capability", 5))
    errors: list[str] = []
    warnings: list[str] = []
    rows: list[Coverage] = []
    seen: dict[str, str] = {}

    declared = battery.get("capabilities", {})
    missing = [cap for cap in CAPABILITIES if cap not in declared]
    extra = [cap for cap in declared if cap not in CAPABILITIES]
    if missing:
        errors.append(f"capabilities missing from battery: {missing}")
    if extra:
        errors.append(f"unknown capabilities in battery: {extra}")

    for cap in CAPABILITIES:
        slots = declared.get(cap, [])
        implemented = [s["task_id"] for s in slots if s.get("task_id")]
        planned = sum(1 for s in slots if not s.get("task_id"))
        if len(slots) != target:
            errors.append(f"{cap}: {len(slots)} slots, expected {target}")
        for task_id in implemented:
            if task_id in seen and seen[task_id] != cap:
                warnings.append(f"{task_id} serves both {seen[task_id]} and {cap}: its delta is correlated across both")
            seen[task_id] = cap
        rows.append(Coverage(cap, implemented, planned, target))
    return rows, errors, warnings


def task_ids(battery: dict | None = None) -> list[str]:
    battery = battery or load()
    ids: list[str] = []
    for slots in battery.get("capabilities", {}).values():
        for slot in slots:
            if slot.get("task_id") and slot["task_id"] not in ids:
                ids.append(slot["task_id"])
    return ids


def markdown(rows: list[Coverage], warnings: list[str] | None = None) -> str:
    total = sum(len(r.implemented) for r in rows)
    target = sum(r.target for r in rows)
    distinct = len({t for r in rows for t in r.implemented})
    lines = [
        "# Capability regression battery",
        "",
        f"{total} of {target} slots filled, using {distinct} distinct tasks. A capability with fewer than its",
        "target cannot detect a regression smaller than the sampling noise; the report says so rather than",
        "rounding up.",
        "",
        "| Capability | Implemented | Planned | Target | Complete | Tasks |",
        "|------------|-------------|---------|--------|----------|-------|",
    ]
    for row in rows:
        lines.append(
            f"| {row.capability} | {len(row.implemented)} | {row.planned} | {row.target} | "
            f"{'yes' if row.complete else 'no'} | {', '.join(row.implemented) or '—'} |"
        )
    if warnings:
        lines += ["", "## Warnings", ""]
        lines += [f"- {w}" for w in warnings]
    return "\n".join(lines) + "\n"
