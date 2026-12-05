#!/usr/bin/env python3
"""Validate Neko Code dataset records against the schema and the governance gates.

Gates enforced (see public-docs/schemas.md section 6):
  G1 schema, G2 provenance (schema-level), G3 licence, G4/G5 secrets and PII,
  G6 dedup, G7 evidence resolvability, G8 verification, G9 human review,
  G10 split integrity.

Usage:
    python datasets/tools/validate_dataset.py RECORDS.jsonl [more.jsonl ...]
    python datasets/tools/validate_dataset.py --manifest out.json RECORDS.jsonl

Exit codes: 0 clean, 1 violations, 2 usage or environment error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from neko.teachers.policy import teacher_errors

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "record.schema.json"

FAMILY_CAPABILITIES = {
    "fundamentals": {"understand_before_modify", "debugging_root_cause", "multi_language"},
    "language_specialization": {"understand_before_modify", "debugging_root_cause", "multi_language"},
    "architecture": {"architecture", "planning_decision", "repo_comprehension"},
    "repo_comprehension": {"repo_comprehension", "dependency_analysis", "understand_before_modify"},
    "multi_file_change": {"cross_repo_context", "repo_comprehension", "understand_before_modify"},
    "debugging": {"debugging_root_cause", "understand_before_modify", "calibration"},
    "documentation_analysis": {"research_documentation", "repo_comprehension"},
    "investigation": {"debugging_root_cause", "repo_comprehension", "calibration"},
    "technical_decision": {"planning_decision", "architecture", "calibration"},
    "interoperability": {"interoperability", "multi_language", "dependency_analysis"},
}


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def repository_urls(rec: dict) -> list[str]:
    related = rec.get("related_repositories")
    repositories = [rec.get("repository"), *(related if isinstance(related, list) else [])]
    return [repo["url"] for repo in repositories if isinstance(repo, dict) and "url" in repo]


def normalise_repo(url: str) -> str:
    u = url.strip().lower()
    for prefix in ("https://", "http://"):
        u = u.removeprefix(prefix)
    u = u.rstrip("/")
    u = u.removesuffix(".git")
    return u


def iter_records(paths: list[Path]):
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as exc:
                    yield path, lineno, {"__parse_error__": f"line {lineno}: {exc}"}
                    continue
                if not isinstance(rec, dict):
                    yield path, lineno, {"__parse_error__": f"line {lineno}: expected a JSON object"}
                    continue
                yield path, lineno, rec


def check_record(rec: dict, schema: dict, validator_cls) -> tuple[list, list]:
    """Return (violations, warnings) for a single record."""
    violations: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []

    if "__parse_error__" in rec:
        return [("JSON_PARSE", rec["__parse_error__"])], []

    for err in sorted(validator_cls(schema).iter_errors(rec), key=lambda e: tuple(str(p) for p in e.path)):
        where = "/".join(str(p) for p in err.path) or "<root>"
        violations.append(("SCHEMA", f"{where}: {err.message}"))
    if violations:
        # Deeper checks assume a well-formed record.
        return violations, warnings

    rid = rec["id"]

    # Public provenance contract; the permitted teacher is a private policy decision.
    for message in teacher_errors(rec["provenance"], require_permitted=True):
        violations.append(("TEACHER_POLICY", f"{rid}: {message}"))

    # G7 evidence resolvability
    ev_ids = [e["id"] for e in rec["evidence"]]
    dup_ids = [i for i, n in Counter(ev_ids).items() if n > 1]
    if dup_ids:
        violations.append(("EVIDENCE_DUP_ID", f"{rid}: duplicate evidence ids {sorted(dup_ids)}"))
    known = set(ev_ids)
    for ev in rec["evidence"]:
        if ev["kind"] == "source" and not ev.get("path"):
            violations.append(("EVIDENCE_NO_PATH", f"{rid}: source evidence '{ev['id']}' has no path"))
    for claim in rec["claims"]:
        missing = [r for r in claim["evidence_refs"] if r not in known]
        if missing:
            violations.append(
                ("CLAIM_REF_UNRESOLVED", f"{rid}: claim '{claim['text'][:40]}...' -> {missing}")
            )
    for step in rec["trajectory"]:
        missing = [r for r in step.get("evidence_refs", []) if r not in known]
        if missing:
            violations.append(("STEP_REF_UNRESOLVED", f"{rid}: {step['kind']} step -> {missing}"))

    # G8 verification must name its evidence
    ver = rec["verification"]
    if ver["result"] == "pass":
        has_command = bool(ver.get("command"))
        rubric_ok = ver["signal"] == "rubric" and bool(rec["task"]["acceptance"].get("rubric"))
        if not (has_command or rubric_ok):
            violations.append(
                ("VERIFY_UNSUPPORTED", f"{rid}: result 'pass' without a command or rubric")
            )
    if ver["signal"] == "none" and rec["difficulty"] >= 4:
        warnings.append(("VERIFY_WEAK", f"{rid}: difficulty {rec['difficulty']} with no signal"))

    # G3 licence posture (D11), applied to every repository in the set.
    redist = rec["license"]["redistribution"]
    for repository in [rec["repository"], *rec.get("related_repositories", [])]:
        lclass = repository["license_class"]
        label = repository.get("name") or repository.get("url", "repository")
        if lclass == "unknown":
            violations.append(("LICENSE_UNKNOWN", f"{rid}/{label}: unclassified licence"))
        if lclass == "strong_copyleft" and redist == "allowed":
            violations.append(
                ("LICENSE_COPYLEFT", f"{rid}/{label}: strong copyleft must not be redistributed verbatim")
            )
        if lclass == "weak_copyleft" and redist == "allowed" and not rec.get("quality", {}).get("notes"):
            warnings.append(("LICENSE_WEAK_COPYLEFT", f"{rid}/{label}: weak copyleft redistribution needs a note"))

    # G4/G5 scan
    for key in ("secret_status", "pii_status"):
        if rec["scan"][key] == "quarantined":
            violations.append(("SCAN_QUARANTINED", f"{rid}: {key} quarantined"))

    # G9 human review
    if rec["difficulty"] >= 4:
        if not rec["provenance"]["human_reviewed"]:
            violations.append(("REVIEW_REQUIRED", f"{rid}: difficulty >= 4 requires human review"))
        if not rec.get("quality", {}).get("reviewer"):
            violations.append(("REVIEWER_MISSING", f"{rid}: difficulty >= 4 requires a reviewer id"))

    # Family / capability coherence
    allowed = FAMILY_CAPABILITIES.get(rec["family"], set())
    stray = [c for c in rec["capabilities"] if c not in allowed]
    if stray:
        warnings.append(("FAMILY_CAPABILITY", f"{rid}: {stray} unusual for family {rec['family']}"))

    # Claim-label diversity (P4): a record that never admits uncertainty is suspicious
    types = {c["type"] for c in rec["claims"]}
    if rec["difficulty"] >= 4 and types == {"fact"}:
        warnings.append(("NO_INFERENCE_LABELS", f"{rid}: only 'fact' claims at difficulty >= 4"))

    return violations, warnings


def check_corpus(records: list[dict], check_splits: bool) -> list[tuple[str, str]]:
    violations: list[tuple[str, str]] = []
    ids = Counter(r["id"] for r in records if "id" in r)
    for rid, n in ids.items():
        if n > 1:
            violations.append(("DUP_ID", f"{rid}: appears {n} times"))

    hashes = defaultdict(set)
    for r in records:
        if "dedup" in r and "id" in r:
            hashes[r["dedup"]["content_hash"]].add(r["id"])
    for h, owners in hashes.items():
        if len(owners) > 1:
            violations.append(("DUP_CONTENT", f"{h[:20]}...: shared by {sorted(owners)}"))

    if not check_splits:
        return violations

    repo_splits = defaultdict(set)
    for r in records:
        if not isinstance(r, dict):
            continue
        if "split" in r:
            for url in repository_urls(r):
                repo_splits[normalise_repo(url)].add(r["split"])
    for repo, splits in repo_splits.items():
        if len(splits) > 1:
            violations.append(("SPLIT_REPO_LEAK", f"{repo}: split across {sorted(splits)}"))

    cluster_splits = defaultdict(set)
    for r in records:
        if not isinstance(r, dict):
            continue
        dedup = r.get("dedup")
        cluster = dedup.get("near_dup_cluster") if isinstance(dedup, dict) else None
        if cluster and "split" in r:
            cluster_splits[cluster].add(r["split"])
    for cluster, splits in cluster_splits.items():
        if len(splits) > 1:
            violations.append(("SPLIT_CLUSTER_LEAK", f"{cluster}: split across {sorted(splits)}"))
    return violations


def build_manifest(paths: list[Path], records: list[dict]) -> dict:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.read_bytes())
    return {
        "schema_version": "1.1",
        "sha256": digest.hexdigest(),
        "record_count": len(records),
        "tokens": sum(r.get("tokens", 0) for r in records),
        "family_mix": dict(sorted(Counter(r.get("family", "unknown") for r in records).items())),
        "language_mix": dict(
            sorted(Counter(l for r in records for l in r.get("languages", [])).items())
        ),
        "difficulty_mix": dict(
            sorted((str(k), v) for k, v in Counter(r.get("difficulty") for r in records).items())
        ),
        "split_mix": dict(sorted(Counter(r.get("split", "unknown") for r in records).items())),
        "license_class_mix": dict(
            sorted(
                Counter(
                    (r.get("repository") or {}).get("license_class", "unknown")
                    for r in records
                ).items()
            )
        ),
        "verification_mix": dict(
            sorted(
                Counter(
                    (r.get("verification") or {}).get("signal", "unknown")
                    for r in records
                ).items()
            )
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate Neko Code dataset records.")
    ap.add_argument("paths", nargs="+", type=Path, help="JSONL record files")
    ap.add_argument("--manifest", type=Path, help="write a dataset manifest here")
    ap.add_argument("--check-splits", dest="check_splits", action="store_true", default=True)
    ap.add_argument("--no-check-splits", dest="check_splits", action="store_false")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    args = ap.parse_args(argv)

    try:
        import jsonschema
    except ImportError:
        print("error: jsonschema is required (pip install jsonschema)", file=sys.stderr)
        return 2

    missing = [p for p in args.paths if not p.is_file()]
    if missing:
        print(f"error: not found: {missing}", file=sys.stderr)
        return 2

    schema = load_schema()
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)

    violations: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []
    records: list[dict] = []

    for path, lineno, rec in iter_records(args.paths):
        v, w = check_record(rec, schema, validator_cls)
        violations.extend((code, f"{path.name}:{lineno} {msg}") for code, msg in v)
        warnings.extend((code, f"{path.name}:{lineno} {msg}") for code, msg in w)
        if "__parse_error__" not in rec:
            records.append(rec)

    violations.extend(check_corpus(records, args.check_splits))

    manifest = build_manifest(args.paths, records) if records and not violations else None
    if args.manifest and manifest:
        args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    failed = bool(violations) or (args.strict and bool(warnings))

    if args.json:
        print(
            json.dumps(
                {
                    "ok": not failed,
                    "records": len(records),
                    "violations": [{"code": c, "detail": d} for c, d in violations],
                    "warnings": [{"code": c, "detail": d} for c, d in warnings],
                    "manifest": manifest,
                },
                indent=2,
            )
        )
    else:
        for code, detail in violations:
            print(f"VIOLATION [{code}] {detail}")
        for code, detail in warnings:
            print(f"warning   [{code}] {detail}")
        status = "FAIL" if failed else "OK"
        print(f"\n{status}: {len(records)} records, {len(violations)} violations, {len(warnings)} warnings")
        if manifest:
            print(
                "families: "
                + ", ".join(f"{k}={v}" for k, v in manifest["family_mix"].items())
            )

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
