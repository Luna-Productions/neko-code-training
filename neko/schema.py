"""JSON Schema loading and validation.

Schema validation is the only place that requires a third-party package
(``jsonschema``). When it is missing the callers must fail loudly rather than
skip the gate, so ``SchemaUnavailable`` is raised instead of returning "ok".
"""

from __future__ import annotations

from pathlib import Path

from neko import jsonio


class SchemaUnavailable(RuntimeError):
    """Raised when jsonschema is not installed."""


def load(path: Path) -> dict:
    return jsonio.read_json(path)  # type: ignore[return-value]


def _validator(schema: dict):
    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover - exercised by an explicit test
        raise SchemaUnavailable("jsonschema is required (pip install jsonschema)") from exc
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    return validator_cls(schema)


def errors(record: object, schema: dict) -> list[str]:
    """Return human-readable schema errors for one record."""
    validator = _validator(schema)
    out = []
    for err in sorted(validator.iter_errors(record), key=lambda e: tuple(str(p) for p in e.path)):
        where = "/".join(str(p) for p in err.path) or "(root)"
        out.append(f"{where}: {err.message}")
    return out
