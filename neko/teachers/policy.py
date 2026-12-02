"""Admission rules for AI-generated training examples.

This module is the single place that decides whether a provenance block is
admissible. It checks the public provenance contract and deliberately does not
call any provider. Which teacher is permitted is a private policy decision.
"""

from __future__ import annotations

import re

USAGE_PERMISSIONS = frozenset({"permitted", "unverified", "prohibited"})
TEACHER_FIELDS = (
    "provider",
    "model_id",
    "model_version",
    "generated_at",
    "prompt_ref",
    "usage_permission",
    "license",
)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_ai_generated(provenance: dict) -> bool:
    """A record is AI-generated if either provenance marker says so."""
    generator = provenance.get("generator")
    kind = generator.get("kind") if isinstance(generator, dict) else None
    return provenance.get("source") == "open_model" or kind == "open_model"


def teacher_errors(provenance: dict, *, require_permitted: bool = True) -> list[str]:
    """Return policy errors for one provenance block.

    ``require_permitted`` is true for accepted training records and false for
    candidates that are still under review.
    """
    if not is_ai_generated(provenance):
        if "teacher" in provenance:
            return ["provenance.teacher is only valid for open_model records"]
        return []

    teacher = provenance.get("teacher")
    if not isinstance(teacher, dict):
        return ["open_model records require provenance.teacher"]

    errors: list[str] = []
    for field in TEACHER_FIELDS:
        value = teacher.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"provenance.teacher.{field} is required")

    permission = teacher.get("usage_permission")
    if permission == "prohibited":
        errors.append("prohibited teacher output cannot enter the dataset")
    elif permission not in USAGE_PERMISSIONS:
        errors.append(
            "provenance.teacher.usage_permission must be permitted, "
            "unverified, or prohibited"
        )
    elif require_permitted and permission != "permitted":
        errors.append(
            "accepted records require provenance.teacher.usage_permission = 'permitted'"
        )

    generated_at = teacher.get("generated_at")
    if isinstance(generated_at, str) and generated_at and not _DATE.match(generated_at):
        errors.append("provenance.teacher.generated_at must be YYYY-MM-DD")

    return errors
