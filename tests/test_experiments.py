"""Tests for the experiment run-record schema, validator, and registry.

Run with: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "experiments/tools/validate_runs.py"
SCHEMA = ROOT / "experiments/schema/run-record.schema.json"
REGISTRY = ROOT / "experiments/registry.jsonl"


def probe_run() -> dict:
    return {
        "run_id": "R-000001",
        "started_at": "2026-11-29T14:21:00Z",
        "finished_at": "2026-11-29T14:21:02Z",
        "stage": "S0",
        "kind": "probe",
        "platform": "local",
        "accelerator": "none",
        "base_model": "n/a",
        "dataset_manifest": "n/a",
        "config_sha256": "n/a",
        "git_commit": "88af1ff",
        "seed": 0,
        "metrics": {"cpu_cores": 4},
        "outcome": "completed",
        "notes": "probe",
    }


def training_run(**overrides) -> dict:
    rec = {
        "run_id": "R-000002",
        "started_at": "2026-12-01T10:00:00Z",
        "finished_at": "2026-12-01T12:30:00Z",
        "stage": "S2",
        "kind": "sft",
        "platform": "kaggle",
        "accelerator": "GPU measured at probe, 16 GB",
        "rung": "12-16 GB",
        "base_model": "open-model@rev1",
        "dataset_manifest": "a" * 64,
        "config_sha256": "b" * 64,
        "git_commit": "abc1234",
        "seed": 1,
        "hypothesis": "masking observations raises T1 resolve rate",
        "primary_metric": "t1_resolve",
        "decision_rule": ">= +8pp with 95% CI excluding zero",
        "baseline_run_id": "R-000001",
        "eval": {"before": {"t1_resolve": 0.31}, "after": {"t1_resolve": 0.42}},
        "battery": {"passed": 54, "total": 55},
        "resources": {"peak_vram_gb": 15.1, "gpu_seconds": 8100, "tokens_per_s": 1900},
        "metrics": {"t1_resolve": 0.42},
        "verdict": "promote",
        "outcome": "completed",
        "notes": "SFT v1",
    }
    rec.update(overrides)
    return rec


def run_validator(records: list[dict], *extra: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "registry.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR), *extra, str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode, proc.stdout + proc.stderr


class TestSchema(unittest.TestCase):
    def test_schema_is_valid_json_schema(self):
        import jsonschema

        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        jsonschema.validators.validator_for(schema).check_schema(schema)

    def test_stage_enum_includes_rft(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertIn("S2.5", schema["properties"]["stage"]["enum"])

    def test_kind_enum_includes_rft(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertIn("rft", schema["properties"]["kind"]["enum"])

    def test_schema_version_is_frozen_at_v1(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0")

    def test_unknown_schema_version_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(schema_version="2.0")])
        self.assertEqual(code, 1)
        self.assertIn("[E1]", out)

    def test_legacy_record_without_schema_version_still_valid(self):
        code, out = run_validator([probe_run()])
        self.assertEqual(code, 0, out)


class TestRegistry(unittest.TestCase):
    def test_repository_registry_is_clean(self):
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR), str(REGISTRY)], capture_output=True, text=True, check=False
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_summary_reports_delta(self):
        code, out = run_validator([probe_run(), training_run()], "--summary")
        self.assertEqual(code, 0, out)
        self.assertIn("t1_resolve: 0.310 -> 0.420 (+0.110)", out)

    def test_json_output_ok(self):
        code, out = run_validator([probe_run(), training_run()], "--json")
        self.assertEqual(code, 0, out)
        self.assertTrue(json.loads(out)["ok"])


class TestTrainingGates(unittest.TestCase):
    def test_valid_training_run_passes(self):
        code, out = run_validator([probe_run(), training_run()])
        self.assertEqual(code, 0, out)

    def test_missing_baseline_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(baseline_run_id=None)])
        self.assertEqual(code, 1)
        self.assertIn("[E3]", out)

    def test_unresolvable_baseline_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(baseline_run_id="R-000099")])
        self.assertEqual(code, 1)
        self.assertIn("R-000099 is not in the registry", out)

    def test_missing_after_eval_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(eval={"before": {"t1_resolve": 0.31}})])
        self.assertEqual(code, 1)
        self.assertIn("[E4]", out)

    def test_missing_resources_is_rejected(self):
        rec = training_run()
        del rec["resources"]
        code, out = run_validator([probe_run(), rec])
        self.assertEqual(code, 1)
        self.assertIn("[E5]", out)

    def test_missing_pre_registration_is_rejected(self):
        rec = training_run()
        del rec["hypothesis"]
        code, out = run_validator([probe_run(), rec])
        self.assertEqual(code, 1)
        self.assertIn("[E6]", out)

    def test_gpu_less_hosted_training_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(accelerator="none")])
        self.assertEqual(code, 1)
        self.assertIn("[E10]", out)

    def test_completed_without_finish_time_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(finished_at=None)])
        self.assertEqual(code, 1)
        self.assertIn("[E1]", out)

    def test_finish_before_start_is_rejected(self):
        rec = training_run(started_at="2026-12-01T12:00:00Z", finished_at="2026-12-01T10:00:00Z")
        code, out = run_validator([probe_run(), rec])
        self.assertEqual(code, 1)
        self.assertIn("[E7]", out)

    def test_negative_seed_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(seed=-1)])
        self.assertEqual(code, 1)
        self.assertIn("[E1]", out)


class TestRegistryIntegrity(unittest.TestCase):
    def test_duplicate_run_id_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(run_id="R-000001")])
        self.assertEqual(code, 1)
        self.assertIn("[E2]", out)

    def test_supersedes_unknown_run_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(supersedes="R-000042")])
        self.assertEqual(code, 1)
        self.assertIn("[E8]", out)

    def test_supersedes_self_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(supersedes="R-000002")])
        self.assertEqual(code, 1)
        self.assertIn("supersedes itself", out)

    def test_unknown_kind_is_rejected(self):
        code, out = run_validator([probe_run(), training_run(kind="rlhf")])
        self.assertEqual(code, 1)
        self.assertIn("[E1]", out)

    def test_non_training_run_needs_no_baseline(self):
        code, out = run_validator([probe_run()])
        self.assertEqual(code, 0, out)

    def test_malformed_eval_block_is_reported_without_a_traceback(self):
        code, out = run_validator([probe_run(), training_run(eval=[])])
        self.assertEqual(code, 1, out)
        self.assertIn("[E1]", out)
        self.assertNotIn("Traceback", out)

    def test_malformed_supersedes_is_reported_without_a_traceback(self):
        code, out = run_validator([probe_run(), training_run(supersedes=["R-000001"])])
        self.assertEqual(code, 1, out)
        self.assertIn("[E1]", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
