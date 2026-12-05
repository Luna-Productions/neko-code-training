"""Tests for the dataset validator, benchmark schema, and platform probe.

Run with: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, relpath: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relpath)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


validator = load_module("neko_validate", "datasets/tools/validate_dataset.py")
probe = load_module("neko_probe", "platforms/probe_env.py")

RECORDS = ROOT / "datasets/examples/records.jsonl"
TASKS = ROOT / "benchmarks/examples/tasks.jsonl"


def load_records() -> list[dict]:
    return [json.loads(line) for line in RECORDS.read_text(encoding="utf-8").splitlines() if line]


def base_record() -> dict:
    return copy.deepcopy(load_records()[0])


def write_jsonl(path: Path, records: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path


def run_validator(records: list[dict], *extra: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        path = write_jsonl(Path(tmp) / "records.jsonl", records)
        return subprocess.run(
            [sys.executable, str(ROOT / "datasets/tools/validate_dataset.py"), str(path), *extra],
            capture_output=True,
            text=True,
            check=False,
        )


class ExampleDataTests(unittest.TestCase):
    def test_example_records_pass(self):
        result = run_validator(load_records())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK: 3 records", result.stdout)

    def test_non_object_record_is_reported_without_traceback(self):
        result = run_validator([["not", "an", "object"]])
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected a JSON object", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_manifest_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = Path(tmp) / "manifest.json"
            result = run_validator(load_records(), "--manifest", str(manifest_path))
            self.assertEqual(result.returncode, 0, result.stdout)
            manifest = json.loads(manifest_path.read_text())
        self.assertEqual(manifest["record_count"], 3)
        self.assertEqual(manifest["family_mix"]["debugging"], 1)
        self.assertEqual(manifest["split_mix"], {"test": 1, "train": 1, "val": 1})
        self.assertEqual(len(manifest["sha256"]), 64)

    def test_json_report_is_machine_readable(self):
        result = run_validator(load_records(), "--json")
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["violations"], [])

    def test_benchmark_examples_match_schema(self):
        import jsonschema

        schema = json.loads((ROOT / "benchmarks/schema/task.schema.json").read_text())
        cls = jsonschema.validators.validator_for(schema)
        cls.check_schema(schema)
        tasks = [json.loads(line) for line in TASKS.read_text().splitlines() if line]
        self.assertEqual(len(tasks), 4)
        for task in tasks:
            cls(schema).validate(task)
        self.assertEqual({t["tier"] for t in tasks}, {1, 3, 4, 5})


class PolicyViolationTests(unittest.TestCase):
    def assert_violation(self, records: list[dict], code: str):
        result = run_validator(records)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f"[{code}]", result.stdout)

    def test_strong_copyleft_cannot_be_redistributed(self):
        rec = base_record()
        rec["repository"]["license_class"] = "strong_copyleft"
        rec["license"]["redistribution"] = "allowed"
        self.assert_violation([rec], "LICENSE_COPYLEFT")

    def test_unknown_licence_rejected(self):
        rec = base_record()
        rec["repository"]["license_class"] = "unknown"
        self.assert_violation([rec], "LICENSE_UNKNOWN")

    def test_quarantined_secret_rejected(self):
        rec = base_record()
        rec["scan"]["secret_status"] = "quarantined"
        self.assert_violation([rec], "SCAN_QUARANTINED")

    def test_unresolved_claim_reference(self):
        rec = base_record()
        rec["claims"][0]["evidence_refs"] = ["e404"]
        self.assert_violation([rec], "CLAIM_REF_UNRESOLVED")

    def test_source_evidence_requires_path(self):
        rec = base_record()
        del rec["evidence"][0]["path"]
        self.assert_violation([rec], "EVIDENCE_NO_PATH")

    def test_pass_without_command_or_rubric(self):
        rec = base_record()
        del rec["verification"]["command"]
        self.assert_violation([rec], "VERIFY_UNSUPPORTED")

    def test_difficulty_four_requires_human_review(self):
        rec = base_record()
        rec["difficulty"] = 4
        rec["provenance"]["human_reviewed"] = False
        self.assert_violation([rec], "REVIEW_REQUIRED")

    def test_duplicate_ids(self):
        self.assert_violation([base_record(), base_record()], "DUP_ID")

    def test_duplicate_content_hash(self):
        a, b = base_record(), base_record()
        b["id"] = "neko-debug-000099"
        self.assert_violation([a, b], "DUP_CONTENT")

    def test_repository_split_leak(self):
        a, b = base_record(), base_record()
        b["id"] = "neko-debug-000098"
        b["split"] = "holdout"
        b["dedup"]["content_hash"] = "sha256:" + "1" * 64
        self.assert_violation([a, b], "SPLIT_REPO_LEAK")

    def test_near_duplicate_cluster_split_leak(self):
        a, b = base_record(), base_record()
        b["id"] = "neko-debug-000097"
        b["split"] = "val"
        b["repository"]["url"] = "https://github.com/neko-code-fixtures/async-pool-fork"
        b["dedup"] = {"content_hash": "sha256:" + "2" * 64, "near_dup_cluster": "cluster-7"}
        a["dedup"]["near_dup_cluster"] = "cluster-7"
        self.assert_violation([a, b], "SPLIT_CLUSTER_LEAK")

    def test_schema_rejects_excluded_language(self):
        rec = base_record()
        rec["languages"] = ["kotlin"]
        self.assert_violation([rec], "SCHEMA")

    def test_schema_rejects_framework_as_language(self):
        rec = base_record()
        rec["languages"] = ["react"]
        self.assert_violation([rec], "SCHEMA")

    def test_warning_does_not_fail_unless_strict(self):
        rec = base_record()
        rec["claims"] = [
            {"text": "Only fact-labelled claim in this record.", "type": "fact", "evidence_refs": ["e1"]}
        ]
        rec["difficulty"] = 4
        rec["quality"] = {"reviewer": "curator-a", "score": 4.0}
        plain = run_validator([rec])
        strict = run_validator([rec], "--strict")
        self.assertEqual(plain.returncode, 0, plain.stdout)
        self.assertIn("NO_INFERENCE_LABELS", plain.stdout)
        self.assertEqual(strict.returncode, 1)

    def test_duplicate_evidence_ids_rejected(self):
        rec = base_record()
        rec["evidence"].append(copy.deepcopy(rec["evidence"][0]))
        self.assert_violation([rec], "EVIDENCE_DUP_ID")

    def test_unresolved_trajectory_reference(self):
        rec = base_record()
        rec["trajectory"][0]["evidence_refs"] = ["e404"]
        self.assert_violation([rec], "STEP_REF_UNRESOLVED")

    def test_missing_reviewer_id_rejected(self):
        rec = base_record()
        rec["difficulty"] = 4
        rec["provenance"]["human_reviewed"] = True
        rec["quality"] = {"score": 4.0}
        self.assert_violation([rec], "REVIEWER_MISSING")

    def test_quarantined_pii_rejected(self):
        rec = base_record()
        rec["scan"]["pii_status"] = "quarantined"
        self.assert_violation([rec], "SCAN_QUARANTINED")

    def test_missing_provenance_fields_rejected(self):
        for field in ("source", "collected_at", "generator", "human_reviewed"):
            with self.subTest(field=field):
                rec = base_record()
                del rec["provenance"][field]
                self.assert_violation([rec], "SCHEMA")

    def test_strong_copyleft_related_repository_rejected(self):
        rec = base_record()
        rec["related_repositories"] = [{
            "name": "shared",
            "url": "https://github.com/neko-code-fixtures/shared-strong-copyleft",
            "commit": "abcdef0",
            "license": "GPL-3.0-only",
            "license_class": "strong_copyleft",
        }]
        self.assert_violation([rec], "LICENSE_COPYLEFT")

    def test_related_repository_participates_in_split_leak(self):
        records = load_records()
        related = {
            "name": "shared",
            "url": "https://github.com/neko-code-fixtures/shared-contract",
            "commit": "abcdef0",
            "license": "MIT",
            "license_class": "permissive",
        }
        records[0]["related_repositories"] = [related]
        records[1]["related_repositories"] = [related]
        result = run_validator(records)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("[SPLIT_REPO_LEAK]", result.stdout)

    def test_weak_copyleft_warning_is_strict_failure(self):
        rec = base_record()
        rec["repository"]["license_class"] = "weak_copyleft"
        rec["license"]["redistribution"] = "allowed"
        rec["quality"].pop("notes", None)
        result = run_validator([rec], "--strict")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("[LICENSE_WEAK_COPYLEFT]", result.stdout)

    def test_family_capability_warning_is_strict_failure(self):
        rec = base_record()
        rec["capabilities"] = ["architecture"]
        result = run_validator([rec], "--strict")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("[FAMILY_CAPABILITY]", result.stdout)

    def test_verify_weak_warning_is_strict_failure(self):
        rec = base_record()
        rec["difficulty"] = 4
        rec["provenance"]["human_reviewed"] = True
        rec["quality"] = {"reviewer": "curator-a", "score": 4.0}
        rec["verification"] = {"signal": "none", "result": "not_run"}
        result = run_validator([rec], "--strict")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("[VERIFY_WEAK]", result.stdout)

    def test_invalid_json_line_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.jsonl"
            path.write_text("{not json}\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "datasets/tools/validate_dataset.py"), str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("JSON_PARSE", result.stdout)

    def test_invalid_record_with_manifest_fails_cleanly(self):
        rec = base_record()
        del rec["family"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            manifest = Path(tmp) / "manifest.json"
            path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "datasets/tools/validate_dataset.py"),
                    str(path),
                    "--manifest",
                    str(manifest),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("SCHEMA", result.stdout)
            self.assertNotIn("Traceback", result.stdout + result.stderr)
            self.assertFalse(manifest.exists())


class ProbeTests(unittest.TestCase):
    def test_report_has_required_sections(self):
        import argparse

        args = argparse.Namespace(workdir=str(ROOT), torch=False, bench=False, matmul_size=64, matmul_iters=1)
        report = probe.build_report(args)
        for key in ("platform", "python", "cpu", "memory", "disk", "gpu", "packages", "probed_at"):
            self.assertIn(key, report)
        self.assertIn(report["platform"], {"local", "colab", "kaggle"})
        self.assertGreater(report["cpu"]["logical_cores"], 0)
        self.assertGreater(report["disk"]["total_gb"], 0)

    def test_matrix_row_is_markdown(self):
        import argparse

        args = argparse.Namespace(workdir=str(ROOT), torch=False, bench=False, matmul_size=64, matmul_iters=1)
        row = probe.matrix_row(probe.build_report(args))
        self.assertTrue(row.startswith("| "))
        self.assertEqual(row.count("|"), 9)

    def test_cli_writes_report_and_appends_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "probe.json"
            matrix = Path(tmp) / "matrix.md"
            matrix.write_text("| header |\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "platforms/probe_env.py"),
                    "--workdir",
                    str(ROOT),
                    "--out",
                    str(out),
                    "--append-matrix",
                    str(matrix),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(out.read_text())["platform"], "local")
            self.assertEqual(len(matrix.read_text().strip().splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
