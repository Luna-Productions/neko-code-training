#!/usr/bin/env python3
"""Validate a seed corpus inventory.

Standard library only. Checks identity, provenance, licence classification,
redistribution policy, and pinned revisions. It does not approve a corpus for
training; it only rejects entries that are internally inconsistent or incomplete.

Usage:
    python datasets/tools/validate_inventory.py <inventory.jsonl>

The seed inventory itself is private and lives in luna-1. This public tool
validates any inventory supplied by the caller.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REQUIRED = (
    "repository", "canonical_url", "collection_date", "pinned_revision", "license_spdx",
    "license_class", "redistribution", "intended_use", "restrictions", "verification_status",
    "provenance",
)
LICENSE_CLASSES = {"permissive", "weak_copyleft", "strong_copyleft", "unknown"}
REDISTRIBUTION = {"allowed", "analysis_only", "forbidden"}
INTENDED_USE = {"s1_pretraining", "s1_analysis_only", "unresolved"}
VERIFICATION = {"verified_github_api", "verified_license_text", "unresolved"}
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA = re.compile(r"^[0-9a-f]{40}$")


def load(path: Path) -> list[dict]:
    rows = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            rows.append({"__error__": f"line {lineno}: invalid JSON: {exc}"})
            continue
        row["__line__"] = lineno
        rows.append(row)
    return rows


def check(row: dict) -> list[str]:
    if "__error__" in row:
        return [row["__error__"]]
    errors = []
    missing = [field for field in REQUIRED if not row.get(field)]
    if missing:
        errors.append(f"missing fields: {', '.join(missing)}")
    repo = row.get("repository", "")
    if not REPO.fullmatch(repo):
        errors.append(f"repository is not owner/name: {repo!r}")
    url = row.get("canonical_url", "")
    if not url.startswith("https://github.com/"):
        errors.append(f"canonical_url is not a GitHub https URL: {url!r}")
    try:
        date.fromisoformat(str(row.get("collection_date", "")))
    except ValueError:
        errors.append("collection_date is not YYYY-MM-DD")
    revision = row.get("pinned_revision", "")
    if row.get("verification_status") != "unresolved" and not SHA.fullmatch(revision):
        errors.append("verified entry needs a 40-hex pinned_revision")
    if row.get("license_class") not in LICENSE_CLASSES:
        errors.append(f"unknown license_class: {row.get('license_class')!r}")
    if row.get("redistribution") not in REDISTRIBUTION:
        errors.append(f"unknown redistribution: {row.get('redistribution')!r}")
    if row.get("intended_use") not in INTENDED_USE:
        errors.append(f"unknown intended_use: {row.get('intended_use')!r}")
    if row.get("verification_status") not in VERIFICATION:
        errors.append(f"unknown verification_status: {row.get('verification_status')!r}")

    klass = row.get("license_class")
    redistribution = row.get("redistribution")
    use = row.get("intended_use")
    if klass == "permissive" and (redistribution != "allowed" or use != "s1_pretraining"):
        errors.append("permissive entry must be allowed for s1_pretraining")
    if klass in {"weak_copyleft", "strong_copyleft"} and (redistribution != "analysis_only" or use != "s1_analysis_only"):
        errors.append(f"{klass} entry must be analysis_only/s1_analysis_only")
    if klass == "unknown" and (redistribution != "forbidden" or use != "unresolved"):
        errors.append("unknown licence must be forbidden/unresolved")
    spdx = str(row.get("license_spdx", "")).upper()
    copyleft_tokens = ("GPL", "AGPL", "LGPL", "MPL", "EPL")
    permissive_tokens = ("MIT", "APACHE-2.0", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "ISC", "PSF-2.0")
    if klass == "permissive" and any(token in spdx for token in copyleft_tokens):
        errors.append(f"permissive class conflicts with SPDX {row.get('license_spdx')!r}")
    if klass in {"weak_copyleft", "strong_copyleft"} and any(token in spdx for token in permissive_tokens):
        errors.append(f"{klass} class conflicts with SPDX {row.get('license_spdx')!r}")
    if row.get("verification_status") == "unresolved" and klass != "unknown":
        errors.append("unresolved verification requires unknown licence class")
    if klass != "unknown" and row.get("verification_status") == "unresolved":
        errors.append("known licence class needs verified status")
    provenance = row.get("provenance")
    if not isinstance(provenance, dict) or not provenance.get("source") or not provenance.get("verified_at"):
        errors.append("provenance needs source and verified_at")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", type=Path)
    args = ap.parse_args(argv)
    if not args.path.is_file():
        print(f"error: no such file: {args.path}", file=sys.stderr)
        return 2
    rows = load(args.path)
    errors = []
    seen = {}
    for row in rows:
        repo = row.get("repository")
        if repo in seen:
            errors.append(f"line {row.get('__line__')}: duplicate repository {repo!r} (first line {seen[repo]})")
        else:
            seen[repo] = row.get("__line__")
        for err in check(row):
            errors.append(f"line {row.get('__line__')}: {err}")
    classes = Counter(row.get("license_class") for row in rows if "__error__" not in row)
    print(f"{'FAIL' if errors else 'OK'}: {len(rows)} entries, {len(errors)} errors")
    print("license classes: " + ", ".join(f"{k}={v}" for k, v in sorted(classes.items())))
    for err in errors:
        print(f"  {err}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
