"""Neko Code experimental infrastructure.

A library of small, stdlib-first modules used by the command-line entry points:

    python -m neko.bench        NekoBench runner
    python -m neko.models       base-model evaluation framework
    python -m neko.regression   capability regression battery
    python -m neko.platforms    environment detection and checkpoint storage

Design rules (see public-docs/architecture.md):
  - Standard library only, plus ``jsonschema`` for schema validation.
  - No network access unless a command explicitly opts in.
  - Nothing that executes third-party code runs without a sandbox decision.
"""

__version__ = "0.1.0"
