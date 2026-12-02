"""Repository paths, resolved once."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

BENCHMARK_TASKS = REPO_ROOT / "benchmarks" / "tasks"
BENCHMARK_FIXTURES = REPO_ROOT / "benchmarks" / "fixtures"
BENCHMARK_SCHEMA = REPO_ROOT / "benchmarks" / "schema" / "task.schema.json"
BENCHMARK_RESULTS = REPO_ROOT / "benchmarks" / "results"

DATASET_SCHEMA = REPO_ROOT / "datasets" / "schema" / "record.schema.json"
DATASET_OUTPUT = REPO_ROOT / "datasets" / "generated"

RUN_SCHEMA = REPO_ROOT / "experiments" / "schema" / "run-record.schema.json"
RUN_REGISTRY = REPO_ROOT / "experiments" / "registry.jsonl"

MODEL_CANDIDATES = REPO_ROOT / "models" / "candidates.json"
REGRESSION_BATTERY = REPO_ROOT / "regression" / "battery.json"
REGRESSION_HISTORY = REPO_ROOT / "regression" / "history"

PROBES = REPO_ROOT / "probes"
CHECKPOINT_ROOT = Path(os.environ.get("NEKO_CHECKPOINT_DIR", REPO_ROOT / "checkpoints"))

SANDBOX_IMAGE = os.environ.get("NEKO_SANDBOX_IMAGE", "python:3.13-slim")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
