"""Provenance policy for AI-generated training data.

Only the policy lives here. Provider clients and generation loops are out of
scope: they would be runtime integrations, and this repository is not the
runtime. See public-docs/README.md.
"""

from neko.teachers.policy import (  # noqa: F401
    TEACHER_FIELDS,
    USAGE_PERMISSIONS,
    is_ai_generated,
    teacher_errors,
)
