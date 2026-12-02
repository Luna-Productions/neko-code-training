"""Public provenance and teacher-policy tests."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import unittest
from pathlib import Path

import jsonschema

from neko import schema
from neko.teachers import policy

ROOT = Path(__file__).resolve().parents[1]
RECORD_SCHEMA = ROOT / "datasets" / "schema" / "record.schema.json"
CANDIDATE_SCHEMA = ROOT / "datasets" / "schema" / "candidate.schema.json"

TEACHER = {
    "provider": "example-provider",
    "model_id": "example/model",
    "model_version": "v1",
    "generated_at": "2026-12-01",
    "prompt_ref": "prompts/example/v1",
    "usage_permission": "permitted",
    "license": "example-license",
}


def _load_validator():
    path = ROOT / "datasets" / "tools" / "validate_dataset.py"
    spec = importlib.util.spec_from_file_location("validate_dataset", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _example_record() -> dict:
    with (ROOT / "datasets" / "examples" / "records.jsonl").open(encoding="utf-8") as fh:
        return json.loads(fh.readline())


def _synthetic_record() -> dict:
    record = copy.deepcopy(_example_record())
    record["provenance"]["source"] = "open_model"
    record["provenance"]["generator"] = {
        "kind": "open_model",
        "name": "example-model",
        "version": "v1",
    }
    record["provenance"]["teacher"] = dict(TEACHER)
    return record


class TestTeacherPolicy(unittest.TestCase):
    def test_documented_teacher_is_accepted(self):
        provenance = _synthetic_record()["provenance"]
        self.assertEqual(policy.teacher_errors(provenance), [])

    def test_provider_is_required(self):
        provenance = _synthetic_record()["provenance"]
        provenance["teacher"]["provider"] = ""
        errors = policy.teacher_errors(provenance)
        self.assertTrue(any("provider is required" in error for error in errors), errors)

    def test_open_model_source_requires_teacher_even_with_tooling_generator(self):
        provenance = _example_record()["provenance"]
        provenance["source"] = "open_model"
        provenance["generator"] = {"kind": "tooling", "name": "x", "version": "1"}
        self.assertEqual(
            policy.teacher_errors(provenance),
            ["open_model records require provenance.teacher"],
        )

    def test_missing_teacher_block_is_rejected(self):
        provenance = _synthetic_record()["provenance"]
        del provenance["teacher"]
        self.assertEqual(
            policy.teacher_errors(provenance),
            ["open_model records require provenance.teacher"],
        )

    def test_unverified_permission_is_rejected_for_accepted_records(self):
        provenance = _synthetic_record()["provenance"]
        provenance["teacher"]["usage_permission"] = "unverified"
        self.assertTrue(policy.teacher_errors(provenance, require_permitted=True))
        self.assertEqual(policy.teacher_errors(provenance, require_permitted=False), [])

    def test_prohibited_permission_is_rejected_at_any_stage(self):
        provenance = _synthetic_record()["provenance"]
        provenance["teacher"]["usage_permission"] = "prohibited"
        self.assertTrue(policy.teacher_errors(provenance, require_permitted=False))
        self.assertTrue(policy.teacher_errors(provenance, require_permitted=True))

    def test_teacher_on_non_ai_record_is_rejected(self):
        provenance = _example_record()["provenance"]
        provenance["teacher"] = dict(TEACHER)
        self.assertEqual(
            policy.teacher_errors(provenance),
            ["provenance.teacher is only valid for open_model records"],
        )

    def test_record_schema_rejects_empty_provider(self):
        record = _synthetic_record()
        record["provenance"]["teacher"]["provider"] = ""
        errors = schema.errors(record, schema.load(RECORD_SCHEMA))
        self.assertTrue(any("provider" in error for error in errors), errors)

    def test_candidate_provenance_accepts_documented_teacher(self):
        candidate = schema.load(CANDIDATE_SCHEMA)
        provenance_schema = candidate["properties"]["provenance"]
        provenance = _synthetic_record()["provenance"]
        self.assertEqual(schema.errors(provenance, provenance_schema), [])

    def test_candidate_provenance_rejects_empty_provider(self):
        candidate = schema.load(CANDIDATE_SCHEMA)
        provenance_schema = candidate["properties"]["provenance"]
        provenance = _synthetic_record()["provenance"]
        provenance["teacher"]["provider"] = ""
        errors = schema.errors(provenance, provenance_schema)
        self.assertTrue(any("provider" in error for error in errors), errors)


class TestDatasetValidatorTeacherRule(unittest.TestCase):
    def setUp(self):
        self.validator = _load_validator()
        self.schema = self.validator.load_schema()
        self.validator_cls = jsonschema.validators.validator_for(self.schema)

    def _violations(self, record: dict):
        violations, _ = self.validator.check_record(
            record, self.schema, self.validator_cls
        )
        return violations

    def test_open_model_record_without_teacher_fails(self):
        record = _synthetic_record()
        del record["provenance"]["teacher"]
        codes = [code for code, _ in self._violations(record)]
        self.assertIn("TEACHER_POLICY", codes)

    def test_open_model_record_with_unverified_teacher_fails(self):
        record = _synthetic_record()
        record["provenance"]["teacher"]["usage_permission"] = "unverified"
        codes = [code for code, _ in self._violations(record)]
        self.assertIn("TEACHER_POLICY", codes)

    def test_open_model_record_with_permitted_teacher_passes(self):
        record = _synthetic_record()
        violations = self._violations(record)
        self.assertEqual([code for code, _ in violations if code == "TEACHER_POLICY"], [])


class TestNoExternalAgentIntegration(unittest.TestCase):
    ACTIVE = ("neko", "datasets", "platforms", "experiments", "models", ".github", "scripts")
    PATTERN = re.compile(
        r"(?i)(import\s+openai|from\s+openai|api\.openai\.com|\bcodex\b|\banthropic\b)"
    )

    def test_no_external_teacher_or_agent_integration_is_enabled(self):
        hits = []
        for directory in self.ACTIVE:
            base = ROOT / directory
            if not base.exists():
                continue
            for path in base.rglob("*"):
                if not path.is_file() or path.suffix not in {
                    ".py",
                    ".json",
                    ".jsonl",
                    ".yml",
                    ".yaml",
                    ".txt",
                    ".toml",
                }:
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                if self.PATTERN.search(text):
                    hits.append(str(path.relative_to(ROOT)))
        self.assertEqual(hits, [], f"external teacher/agent integration found: {hits}")


if __name__ == "__main__":
    unittest.main()
