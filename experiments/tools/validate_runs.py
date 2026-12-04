#!/usr/bin/env python3
"""Validate Neko Code experiment run records against the schema and the stage gates.

Gates enforced (see public-docs/testing.md):
  E1 schema conformance (experiments/schema/run-record.schema.json)
  E2 run ids unique and well-formed
  E3 training runs declare a baseline that exists
  E4 training runs carry before/after evaluation
  E5 training runs carry measured resources
  E6 training runs carry a pre-registration block
  E7 timestamps are parseable and ordered
  E8 supersedes targets exist and are not self-references
  E9 stage/kind consistency (warning)
  E10 a hosted platform cannot run a training kind without a GPU

Usage:
    python experiments/tools/validate_runs.py REGISTRY.jsonl [more.jsonl ...]
    python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
    python experiments/tools/validate_runs.py --json experiments/registry.jsonl

Exit codes: 0 clean, 1 violations, 2 usage or environment error.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "run-record.schema.json"

TRAINING_KINDS = {"sft", "rft", "dpo", "orpo", "kto", "rl", "dapt", "distill"}

EXPECTED_STAGE = {
    "dapt": "S1",
    "sft": "S2",
    "rft": "S2.5",
    "dpo": "S3",
    "kto": "S3",
    "orpo": "S3",
    "rl": "S4",
}


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def iter_records(paths: list[Path]):
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    yield json.loads(line), path, lineno
                except json.JSONDecodeError as exc:
                    yield {"__parse_error__": str(exc)}, path, lineno


def parse_ts(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def check_record(rec: dict, schema: dict, validator_cls) -> tuple[list, list]:
    violations: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []

    if "__parse_error__" in rec:
        return [("E1", f"invalid JSON: {rec['__parse_error__']}")], warnings

    rid = rec.get("run_id", "<no run_id>")

    for err in sorted(validator_cls(schema).iter_errors(rec), key=lambda e: tuple(str(p) for p in e.path)):
        where = "/".join(str(p) for p in err.path) or "(root)"
        violations.append(("E1", f"{rid}: {where}: {err.message}"))

    started = parse_ts(rec.get("started_at"))
    finished = parse_ts(rec.get("finished_at"))
    if rec.get("started_at") and started is None:
        violations.append(("E7", f"{rid}: started_at is not a valid timestamp"))
    if rec.get("finished_at") and finished is None:
        violations.append(("E7", f"{rid}: finished_at is not a valid timestamp"))
    if started and finished and finished < started:
        violations.append(("E7", f"{rid}: finished_at precedes started_at"))

    kind = rec.get("kind")
    stage = rec.get("stage")

    if kind in TRAINING_KINDS:
        if not rec.get("baseline_run_id"):
            violations.append(("E3", f"{rid}: training kind '{kind}' has no baseline_run_id"))
        eval_block = rec.get("eval") if isinstance(rec.get("eval"), dict) else {}
        for side in ("before", "after"):
            if not eval_block.get(side):
                violations.append(("E4", f"{rid}: training kind '{kind}' has no eval.{side}"))
        resources = rec.get("resources") if isinstance(rec.get("resources"), dict) else {}
        if not resources:
            violations.append(("E5", f"{rid}: training kind '{kind}' has no resources block"))
        else:
            if "peak_vram_gb" not in resources and "vram_gb" not in resources:
                violations.append(("E5", f"{rid}: resources lack vram_gb/peak_vram_gb"))
            if "gpu_seconds" not in resources:
                violations.append(("E5", f"{rid}: resources lack gpu_seconds"))
        for field in ("hypothesis", "primary_metric", "decision_rule"):
            if not rec.get(field):
                violations.append(("E6", f"{rid}: training kind '{kind}' has no {field} (pre-registration)"))
        if rec.get("platform") != "local" and str(rec.get("accelerator", "")).lower() in {"none", ""}:
            violations.append(("E10", f"{rid}: platform '{rec.get('platform')}' with no accelerator for '{kind}'"))
        if rec.get("outcome") == "completed" and not rec.get("verdict"):
            warnings.append(("E9", f"{rid}: completed training run has no verdict"))

    expected = EXPECTED_STAGE.get(kind)
    if expected and stage and stage != expected:
        warnings.append(("E9", f"{rid}: kind '{kind}' normally belongs to {expected}, recorded as {stage}"))

    if kind == "eval" and stage not in {"S0"} and not rec.get("battery"):
        warnings.append(("E9", f"{rid}: eval run outside S0 has no battery result"))

    return violations, warnings


def check_registry(records: list[dict]) -> tuple[list, list]:
    violations: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []

    seen: dict[str, int] = {}
    ids = {r.get("run_id") for r in records if isinstance(r.get("run_id"), str)}

    for idx, rec in enumerate(records, start=1):
        rid = rec.get("run_id")
        if not isinstance(rid, str):
            continue
        if rid in seen:
            violations.append(("E2", f"{rid}: duplicate run_id (lines {seen[rid]} and {idx})"))
        else:
            seen[rid] = idx

        baseline = rec.get("baseline_run_id")
        if isinstance(baseline, str) and baseline and baseline not in ids:
            violations.append(("E3", f"{rid}: baseline_run_id {baseline} is not in the registry"))

        sup = rec.get("supersedes")
        if isinstance(sup, str) and sup:
            if sup == rid:
                violations.append(("E8", f"{rid}: supersedes itself"))
            elif sup not in ids:
                violations.append(("E8", f"{rid}: supersedes unknown run {sup}"))

    numbers = [int(rid[2:]) for rid in seen if rid.startswith("R-") and rid[2:].isdigit()]
    if numbers and numbers != sorted(numbers):
        warnings.append(("E2", "run ids are not in ascending order in this file"))

    return violations, warnings


def summarise(records: list[dict]) -> None:
    header = f"{'run':<10} {'stage':<6} {'kind':<7} {'platform':<7} {'accelerator':<22} {'verdict':<8} delta"
    print(header)
    print("-" * len(header))
    for rec in records:
        if "__parse_error__" in rec:
            continue
        eval_block = rec.get("eval") if isinstance(rec.get("eval"), dict) else {}
        before = eval_block.get("before") if isinstance(eval_block.get("before"), dict) else {}
        after = eval_block.get("after") if isinstance(eval_block.get("after"), dict) else {}
        metric = rec.get("primary_metric")
        delta = ""
        if metric and isinstance(before.get(metric), (int, float)) and isinstance(after.get(metric), (int, float)):
            delta = f"{metric}: {before[metric]:.3f} -> {after[metric]:.3f} ({after[metric] - before[metric]:+.3f})"
        print(
            f"{rec.get('run_id', '?'):<10} {rec.get('stage', '?'):<6} {rec.get('kind', '?'):<7} "
            f"{rec.get('platform', '?'):<7} {str(rec.get('accelerator', '?'))[:22]:<22} "
            f"{str(rec.get('verdict', '-')):<8} {delta}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate Neko Code experiment run records.")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--summary", action="store_true", help="print a comparison table")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = ap.parse_args()

    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print(f"error: no such file: {', '.join(missing)}", file=sys.stderr)
        return 2

    try:
        import jsonschema
    except ImportError:
        print("error: jsonschema is required (pip install jsonschema)", file=sys.stderr)
        return 2

    schema = load_schema()
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)

    violations: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []
    records: list[dict] = []

    for rec, path, lineno in iter_records(args.paths):
        records.append(rec)
        v, w = check_record(rec, schema, validator_cls)
        violations.extend((c, f"{path.name}:{lineno} {d}") for c, d in v)
        warnings.extend((c, f"{path.name}:{lineno} {d}") for c, d in w)

    v, w = check_registry(records)
    violations.extend(v)
    warnings.extend(w)

    failed = bool(violations) or (args.strict and bool(warnings))

    if args.json:
        print(
            json.dumps(
                {
                    "ok": not failed,
                    "runs": len(records),
                    "violations": [{"code": c, "detail": d} for c, d in violations],
                    "warnings": [{"code": c, "detail": d} for c, d in warnings],
                },
                indent=2,
            )
        )
    else:
        for code, detail in violations:
            print(f"VIOLATION [{code}] {detail}")
        for code, detail in warnings:
            print(f"warning   [{code}] {detail}")
        print(f"\n{'FAIL' if failed else 'OK'}: {len(records)} runs, "
              f"{len(violations)} violations, {len(warnings)} warnings")
        if args.summary:
            print()
            summarise(records)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
