"""Base-model framework and regression battery tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from neko import jsonio, paths
from neko.models import compare, feasibility, memory, registry
from neko.regression import battery, history


class TestRegistry(unittest.TestCase):
    def test_registry_loads_and_validates(self):
        candidates = registry.load()
        self.assertGreaterEqual(len(candidates), 5)
        errors, warnings = registry.validate(candidates)
        self.assertEqual(errors, [])
        self.assertTrue(warnings)  # licences are unverified by design

    def test_every_candidate_has_a_licence_url(self):
        for cand in registry.load():
            self.assertTrue(cand.raw.get("license_url", "").startswith("https://"), cand.id)

    def test_duplicate_ids_are_rejected(self):
        candidates = registry.load()
        errors, _ = registry.validate(candidates + candidates[:1])
        self.assertTrue(any("duplicate" in e for e in errors))

    def test_missing_field_is_rejected(self):
        raw = dict(registry.load()[0].raw)
        raw.pop("context_tokens")
        errors, _ = registry.validate([registry.Candidate(raw)])
        self.assertTrue(any("context_tokens" in e for e in errors))

    def test_malformed_numeric_fields_are_errors_not_exceptions(self):
        raw = dict(registry.load()[0].raw)
        raw["params_b"] = "not-a-number"
        raw["context_tokens"] = "not-an-integer"
        errors, _ = registry.validate([registry.Candidate(raw)])
        self.assertTrue(any("params_b must be numeric" in e for e in errors), errors)
        self.assertTrue(any("context_tokens must be an integer" in e for e in errors), errors)

    def test_non_deepseek_candidate_cannot_be_training_allowed(self):
        raw = dict(registry.load()[0].raw)
        raw["training_allowed"] = True
        errors, _ = registry.validate([registry.Candidate(raw)])
        self.assertTrue(any("DeepSeek family" in e for e in errors), errors)

    def test_no_candidate_is_training_allowed_before_d1(self):
        self.assertTrue(all(not cand.training_allowed for cand in registry.load()))


class TestMemory(unittest.TestCase):
    def test_weights_scale_with_precision_and_size(self):
        self.assertLess(memory.weights_gb(7, "4bit"), memory.weights_gb(7, "bf16"))
        self.assertLess(memory.weights_gb(3, "4bit"), memory.weights_gb(7, "4bit"))

    def test_unknown_scheme_is_rejected(self):
        with self.assertRaises(ValueError):
            memory.weights_gb(7, "int3")

    def test_training_needs_more_than_inference(self):
        infer = memory.inference(7, "4bit")
        train = memory.training(7, "4bit")
        self.assertGreater(train.total_gb, infer.total_gb)

    def test_longer_sequences_cost_more(self):
        short = memory.training(7, "4bit", seq_len=1024)
        long = memory.training(7, "4bit", seq_len=8192)
        self.assertGreater(long.total_gb, short.total_gb)

    def test_fits_respects_headroom(self):
        est = memory.training(7, "4bit")
        ok, _ = memory.fits(est, vram_gb=est.total_gb, ram_gb=None, headroom=0.85)
        self.assertFalse(ok)
        ok, _ = memory.fits(est, vram_gb=est.total_gb / 0.85 + 1, ram_gb=None, headroom=0.85)
        self.assertTrue(ok)


class TestFeasibility(unittest.TestCase):
    def test_cpu_only_never_claims_trainable(self):
        rows = feasibility.table(registry.load(), vram_gb=None, ram_gb=15)
        self.assertTrue(all(row.verdict != "trainable" for row in rows))
        self.assertTrue(any("no GPU" in row.reason for row in rows))

    def test_small_gpu_trains_small_model_only(self):
        rows = feasibility.table(registry.load(), vram_gb=16, ram_gb=15)
        by_model = {row.model: row for row in rows}
        self.assertEqual(by_model["qwen2.5-coder-1.5b-instruct"].verdict, "trainable")
        self.assertNotEqual(by_model["qwen2.5-coder-14b-instruct"].verdict, "trainable")

    def test_markdown_reports_environment(self):
        rows = feasibility.table(registry.load(), vram_gb=16, ram_gb=15)
        text = feasibility.markdown(rows, vram_gb=16, ram_gb=15)
        self.assertIn("VRAM 16 GB", text)
        self.assertIn("heuristics", text)


class TestCompare(unittest.TestCase):
    def _records(self, model: str, resolved: int, total: int, tier: int = 1):
        return [
            {"model": model, "tier": tier, "score": {"resolved": i < resolved, "correctness": 1.0 if i < resolved else 0.0}}
            for i in range(total)
        ]

    def test_summary_by_model(self):
        summary = compare.summarise(self._records("a", 2, 4) + self._records("b", 4, 4))
        self.assertEqual(summary["a"]["runs"], 4)
        self.assertEqual(summary["a"]["resolve_rate"], 0.5)
        self.assertEqual(summary["b"]["resolve_rate"], 1.0)

    def test_markdown_warns_about_small_samples(self):
        text = compare.markdown(compare.summarise(self._records("a", 1, 2)))
        self.assertIn("underpowered", text)

    def test_load_results_from_run_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "r1"
            run.mkdir()
            jsonio.write_jsonl(run / "results.jsonl", self._records("a", 1, 1))
            records = compare.load_results([Path(tmp)])
            self.assertEqual(len(records), 1)


class TestBattery(unittest.TestCase):
    def test_battery_has_55_slots_and_no_structural_errors(self):
        rows, errors, warnings = battery.coverage(battery.load())
        self.assertEqual(errors, [])
        self.assertEqual(sum(row.target for row in rows), 55)
        self.assertEqual(len(rows), 11)
        self.assertTrue(warnings)  # seed tasks are reused across capabilities

    def test_battery_covers_every_record_capability(self):
        record_schema = json.loads(paths.DATASET_SCHEMA.read_text(encoding="utf-8"))
        expected = set(record_schema["properties"]["capabilities"]["items"]["enum"])
        rows, _, _ = battery.coverage(battery.load())
        self.assertEqual({row.capability for row in rows}, expected)

    def test_every_referenced_task_exists(self):
        from neko.bench import tasks as taskmod

        known = {t.id for t in taskmod.load([paths.BENCHMARK_TASKS])}
        for task_id in battery.task_ids():
            self.assertIn(task_id, known)

    def test_slot_count_error_is_detected(self):
        doc = battery.load()
        doc["capabilities"]["architecture"].pop()
        _, errors, _ = battery.coverage(doc)
        self.assertTrue(any("slots" in e for e in errors))

    def test_missing_capability_is_detected(self):
        doc = battery.load()
        doc["capabilities"].pop("multi_language")
        _, errors, _ = battery.coverage(doc)
        self.assertTrue(any("missing from battery" in e for e in errors))

    def test_markdown_states_the_gap(self):
        rows, _, warnings = battery.coverage(battery.load())
        text = battery.markdown(rows, warnings)
        self.assertIn("of 55 slots filled", text)
        self.assertIn("distinct tasks", text)


class TestHistory(unittest.TestCase):
    def _run_dir(self, tmp: Path, rows: list[dict]) -> Path:
        run = tmp / "run"
        run.mkdir(parents=True)
        jsonio.write_jsonl(run / "results.jsonl", rows)
        return run

    def test_record_and_compare_detects_regression(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base_rows = [{"capabilities": ["debugging_root_cause"], "score": {"resolved": True}} for _ in range(5)]
            cand_rows = [{"capabilities": ["debugging_root_cause"], "score": {"resolved": i < 2}} for i in range(5)]
            history.record("base", self._run_dir(tmp / "b", base_rows), tmp)
            history.record("cand", self._run_dir(tmp / "c", cand_rows), tmp)
            result = history.compare(
                json.loads((tmp / "base.json").read_text()),
                json.loads((tmp / "cand.json").read_text()),
            )
            self.assertTrue(result["blocked"])
            self.assertEqual(result["regressions"], ["debugging_root_cause"])
            self.assertFalse(result["underpowered"])

    def test_small_sample_is_flagged_underpowered(self):
        base = {"checkpoint": "a", "capabilities": {"x": {"tasks": 1, "passed": 1, "rate": 1.0}}}
        cand = {"checkpoint": "b", "capabilities": {"x": {"tasks": 1, "passed": 0, "rate": 0.0}}}
        result = history.compare(base, cand)
        self.assertTrue(result["underpowered"])
        self.assertIn("Underpowered", history.markdown(result))

    def test_capability_missing_from_one_side_is_not_comparable(self):
        base = {"checkpoint": "a", "capabilities": {"x": {"tasks": 5, "passed": 5, "rate": 1.0}}}
        cand = {"checkpoint": "b", "capabilities": {"y": {"tasks": 5, "passed": 5, "rate": 1.0}}}
        result = history.compare(base, cand)
        statuses = {row["capability"]: row["status"] for row in result["rows"]}
        self.assertEqual(statuses["x"], "not_comparable")

    def test_checkpoint_name_cannot_escape_history_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "run"
            run.mkdir()
            jsonio.write_jsonl(run / "results.jsonl", [{"capabilities": ["x"], "score": {"resolved": True}}])
            history_dir = root / "history"
            history_dir.mkdir()
            with self.assertRaises(ValueError):
                history.record("../escape", run, history_dir)
            self.assertFalse((root / "escape.json").exists())


if __name__ == "__main__":
    unittest.main()
