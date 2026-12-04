"""Platform runtime, checkpoint store, notebooks, docs checker, and CI config tests."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from neko import jsonio, paths
from neko.platforms import runtime, store

REPO = paths.REPO_ROOT


class TestRuntime(unittest.TestCase):
    def test_detect_reports_measured_values_only(self):
        env = runtime.detect()
        self.assertIn(env.kind, ("local", "colab", "kaggle"))
        self.assertGreater(env.ram_gb or 0, 0)
        self.assertGreaterEqual(env.disk_free_gb, 0)
        if env.gpu is None:
            self.assertIsNone(env.vram_gb)
        self.assertFalse(env.session_hours_verified)

    def test_session_budget_is_none_without_a_declared_limit(self):
        env = runtime.detect()
        if env.session_hours is None:
            self.assertIsNone(runtime.budget_seconds(env))
        else:
            self.assertAlmostEqual(runtime.budget_seconds(env), env.session_hours * 3600 * 0.7)

    def test_home_override_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("NEKO_HOME")
            os.environ["NEKO_HOME"] = tmp
            try:
                self.assertEqual(runtime.default_home("local"), Path(tmp))
            finally:
                if old is None:
                    os.environ.pop("NEKO_HOME", None)
                else:
                    os.environ["NEKO_HOME"] = old

    def test_from_probe_uses_recorded_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "probe.json"
            jsonio.write_json(
                probe,
                {
                    "platform": "kaggle",
                    "gpu": [{"name": "Tesla T4", "vram_gb": 15.0}],
                    "memory": {"total_gb": 13.0},
                    "disk": {"free_gb": 20.0},
                    "python": {"version": "3.11.9"},
                    "collected_at": "2026-11-29T00:00:00Z",
                },
            )
            env = runtime.from_probe(probe)
            self.assertEqual(env.kind, "kaggle")
            self.assertEqual(env.gpu, "Tesla T4")
            self.assertEqual(env.vram_gb, 15.0)
            self.assertEqual(env.ram_gb, 13.0)
            self.assertTrue(env.has_gpu)

    def test_from_probe_accepts_the_current_probe_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "probe.json"
            jsonio.write_json(
                probe,
                {
                    "platform": "local",
                    "gpu": [],
                    "memory": {"total_gb": 15.62, "available_gb": 13.33},
                    "disk": {"free_gb": 26.13, "total_gb": 26.24},
                    "python": "3.13.15",
                    "probed_at": "2026-12-04T17:45:59+00:00",
                },
            )
            env = runtime.from_probe(probe)
            self.assertEqual(env.kind, "local")
            self.assertIsNone(env.gpu)
            self.assertIsNone(env.vram_gb)
            self.assertEqual(env.ram_gb, 15.62)
            self.assertEqual(env.disk_free_gb, 26.13)
            self.assertEqual(env.python, "3.13.15")
            self.assertEqual(env.probed_at, "2026-12-04T17:45:59+00:00")

    def test_from_probe_rejects_a_non_object_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "probe.json"
            jsonio.write_json(probe, [])
            with self.assertRaises(ValueError):
                runtime.from_probe(probe)


class TestCheckpointStore(unittest.TestCase):
    def test_save_list_verify_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "adapter.bin"
            source.write_bytes(b"weights" * 100)
            cs = store.CheckpointStore(root / "store")
            entry = cs.save(source, "step-100.bin", step=100, notes="first")
            self.assertEqual(entry.step, 100)
            self.assertEqual([e.name for e in cs.list()], ["step-100.bin"])
            self.assertEqual(cs.verify("step-100.bin"), (True, "ok"))

            (root / "store" / "step-100.bin").write_bytes(b"tampered")
            ok, reason = cs.verify("step-100.bin")
            self.assertFalse(ok)
            self.assertIn("hash mismatch", reason)

    def test_prune_keeps_the_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cs = store.CheckpointStore(root / "store")
            for step in (10, 20, 30):
                src = root / f"s{step}.bin"
                src.write_bytes(str(step).encode())
                cs.save(src, f"s{step}.bin", step=step)
            removed = cs.prune(keep=1)
            self.assertEqual(sorted(removed), ["s10.bin", "s20.bin"])
            self.assertEqual([e.name for e in cs.list()], ["s30.bin"])

    def test_invalid_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.bin"
            src.write_bytes(b"x")
            cs = store.CheckpointStore(Path(tmp) / "store")
            for name in ("../escape.bin", "manifest.json", "state.json", ".", ".."):
                with self.assertRaises(store.StoreError):
                    cs.save(src, name)

    def test_symlink_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store_dir = root / "store"
            store_dir.mkdir()
            outside = root / "outside.bin"
            outside.write_bytes(b"original")
            (store_dir / "link.bin").symlink_to(outside)
            source = root / "source.bin"
            source.write_bytes(b"new")
            cs = store.CheckpointStore(store_dir)
            with self.assertRaises(store.StoreError):
                cs.save(source, "link.bin")
            self.assertEqual(outside.read_bytes(), b"original")

    def test_manifest_path_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store_dir = root / "store"
            store_dir.mkdir()
            outside = root / "outside.bin"
            outside.write_bytes(b"x")
            manifest = {
                "checkpoints": [
                    {
                        "name": "outside.bin",
                        "path": "../outside.bin",
                        "sha256": jsonio.sha256_file(outside),
                        "size_bytes": 1,
                        "step": 1,
                        "created_at": "2026-01-01T00:00:00Z",
                        "notes": "",
                    }
                ]
            }
            (store_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            cs = store.CheckpointStore(store_dir)
            ok, reason = cs.verify("outside.bin")
            self.assertFalse(ok)
            self.assertIn("escapes", reason)
            with self.assertRaises(store.StoreError):
                cs.prune(keep=0)
            self.assertTrue(outside.is_file())

    def test_resume_state_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cs = store.CheckpointStore(root)
            self.assertFalse(cs.is_done("t1"))
            cs.mark_done("t1", 1)
            self.assertTrue(cs.is_done("t1", 1))
            self.assertFalse(cs.is_done("t1", 2))
            reopened = store.CheckpointStore(root)
            self.assertEqual(reopened.done(), ["t1#1"])
            reopened.reset()
            self.assertEqual(store.CheckpointStore(root).done(), [])


class TestNotebooks(unittest.TestCase):
    def _notebook(self, name: str) -> dict:
        return json.loads((REPO / "notebooks" / name).read_text(encoding="utf-8"))

    def test_notebooks_are_valid_nbformat_4(self):
        for name in ("neko_colab.ipynb", "neko_kaggle.ipynb"):
            nb = self._notebook(name)
            self.assertEqual(nb["nbformat"], 4)
            self.assertTrue(nb["cells"])
            self.assertTrue(all("cell_type" in c and "source" in c for c in nb["cells"]))

    def test_notebooks_call_the_real_entry_points(self):
        for name in ("neko_colab.ipynb", "neko_kaggle.ipynb"):
            source = "".join("".join(c["source"]) for c in self._notebook(name)["cells"])
            for command in (
                "platforms/probe_env.py",
                "neko.platforms",
                "neko.bench",
                "neko.regression",
                "benchmarks/submissions/reference.jsonl",
                "--allow-host-execution",
            ):
                self.assertIn(command, source, f"{name} missing {command}")

    def test_notebooks_do_not_claim_to_train(self):
        for name in ("neko_colab.ipynb", "neko_kaggle.ipynb"):
            source = "".join("".join(c["source"]) for c in self._notebook(name)["cells"]).lower()
            self.assertIn("does not", source)
            self.assertNotIn("model.train(", source)


class TestDocsChecker(unittest.TestCase):
    def test_repository_documentation_is_clean(self):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "check_docs.py"), "--root", str(REPO)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_broken_link_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "README.md").write_text("# R\n\n[d](public-docs/README.md)\n", encoding="utf-8")
            (root / "docs" / "01-a.md").write_text("# A\n\n[missing](02-b.md)\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "check_docs.py"), "--root", str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("missing link target", result.stdout)

    def test_missing_anchor_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "README.md").write_text("[a](public-docs/README.md)\n", encoding="utf-8")
            (root / "docs" / "01-a.md").write_text("# A\n\n[x](01-a.md#nope)\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "check_docs.py"), "--root", str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("missing anchor", result.stdout)


class TestCiConfig(unittest.TestCase):
    def test_workflow_covers_every_required_gate(self):
        text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        for required in (
            "python -m unittest discover",
            "datasets/tools/validate_dataset.py",
            "neko.bench validate",
            "experiments/tools/validate_runs.py",
            "neko.models validate",
            "compileall",
            "scripts/check_docs.py",
            "scripts/check_restricted.py",
            "make_fixture_submissions.py --check",
            "neko.bench run",
        ):
            self.assertIn(required, text, f"CI missing {required}")

    def test_workflow_pins_actions_and_scopes_permissions(self):
        text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("permissions:", text)
        self.assertIn("contents: read", text)
        for action in ("actions/checkout", "actions/setup-python"):
            self.assertRegex(text, rf"{re.escape(action)}@[0-9a-f]{{40}}\b")

    def test_workflow_does_not_use_docker_backend(self):
        text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("--sandbox none", text)
        self.assertIn("--allow-host-execution", text)


if __name__ == "__main__":
    unittest.main()
