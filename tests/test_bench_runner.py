"""NekoBench runner tests. Every test executes real code paths against the fixtures."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from neko import jsonio, paths
from neko.bench import patch, report, runner, scoring, tasks, verify, workspace
from neko.sandbox import Sandbox, SandboxError, select

REPO = paths.REPO_ROOT


def _sandbox() -> Sandbox:
    return Sandbox(backend="none")


def _tasks():
    return {t.id: t for t in tasks.load([paths.BENCHMARK_TASKS])}


def _submissions(name: str):
    return tasks.load_submissions(REPO / "benchmarks" / "submissions" / name)


def _inline(raw: dict, **kwargs):
    return tasks.Task(raw=raw, source=Path("inline"), **kwargs)


class TestTaskValidation(unittest.TestCase):
    def test_runnable_tasks_validate_cleanly(self):
        loaded = tasks.load([paths.BENCHMARK_TASKS])
        errors, warnings = tasks.validate(loaded, require_runnable=True)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(len(loaded), 10)

    def test_example_tasks_are_drafts(self):
        loaded = tasks.load([REPO / "benchmarks" / "examples"])
        errors, warnings = tasks.validate(loaded)
        self.assertEqual(errors, [])
        self.assertTrue(all(t.is_draft for t in loaded))
        self.assertTrue(any("draft" in w for w in warnings))

    def test_schema_rejects_unknown_tier(self):
        task = json.loads((paths.BENCHMARK_TASKS / "tasks.jsonl").read_text().splitlines()[0])
        task = dict(task, tier=9)
        bad = _inline(task)
        errors, _ = tasks.validate([bad])
        self.assertTrue(any("tier" in e for e in errors))

    def test_coverage_counts_capabilities(self):
        cov = tasks.coverage(tasks.load([paths.BENCHMARK_TASKS]))
        self.assertEqual(cov["runnable"], 10)
        self.assertEqual(cov["by_tier"], {"T1": 1, "T2": 2, "T3": 5, "T4": 1, "T5": 1})

    def test_local_path_cannot_escape_the_repository(self):
        raw = dict(_tasks()["neko-t1-0001"].raw)
        raw["repository"] = dict(raw["repository"], local_path="../outside")
        task = _inline(raw)
        self.assertIsNone(task.local_repo())
        errors, _ = tasks.validate([task])
        self.assertTrue(any("local_path must stay" in e for e in errors))
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(workspace.WorkspaceError):
            workspace.prepare(task, Path(tmp) / "ws")


class TestWorkspaceAndPatch(unittest.TestCase):
    def test_workspace_has_deterministic_git_baseline(self):
        task = _tasks()["neko-t1-0001"]
        with tempfile.TemporaryDirectory() as tmp:
            ws = workspace.prepare(task, Path(tmp) / "ws")
            self.assertTrue(ws.git_baseline)
            self.assertEqual(ws.changed_files(), [])
            self.assertIn("src/pagination.py", ws.snapshot())

    def test_patch_applies_and_is_counted(self):
        task = _tasks()["neko-t1-0001"]
        submission = next(s for s in _submissions("reference.jsonl") if s.task_id == task.id)
        with tempfile.TemporaryDirectory() as tmp:
            ws = workspace.prepare(task, Path(tmp) / "ws")
            info = patch.apply(submission.patch, ws.root)
            self.assertTrue(info.applied, info.error)
            self.assertEqual(info.files, ["src/pagination.py"])
            self.assertEqual((info.insertions, info.deletions), (1, 1))
            self.assertFalse(info.touches_tests)

    def test_invalid_patch_is_rejected_with_reason(self):
        task = _tasks()["neko-t1-0001"]
        with tempfile.TemporaryDirectory() as tmp:
            ws = workspace.prepare(task, Path(tmp) / "ws")
            info = patch.apply(
                "diff --git a/src/pagination.py b/src/pagination.py\n"
                "--- a/src/pagination.py\n+++ b/src/pagination.py\n"
                "@@ -1,1 +1,1 @@\n-does not exist\n+nope\n",
                ws.root,
            )
            self.assertFalse(info.applied)
            self.assertTrue(info.error)

    def test_test_edit_is_detected(self):
        self.assertTrue(patch.is_test_path("tests/test_x.py"))
        self.assertTrue(patch.is_test_path("pkg/__tests__/a.js"))
        self.assertFalse(patch.is_test_path("src/pagination.py"))

    def test_patch_cannot_escape_the_workspace(self):
        task = _tasks()["neko-t1-0001"]
        with tempfile.TemporaryDirectory() as tmp:
            ws = workspace.prepare(task, Path(tmp) / "ws")
            info = patch.apply(
                "diff --git a/../escape.py b/../escape.py\n"
                "--- a/../escape.py\n+++ b/../escape.py\n"
                "@@ -0,0 +1 @@\n+escaped\n",
                ws.root,
            )
            self.assertFalse(info.applied)
            self.assertTrue(info.error)
            self.assertFalse((Path(tmp) / "escape.py").exists())

    def test_plain_unified_diff_headers_are_parsed(self):
        text = "--- src/a.py\n+++ src/a.py\n@@ -1 +1 @@\n-x\n+y\n"
        self.assertEqual(patch.touched_files(text), ["src/a.py"])

    def test_hidden_test_cannot_escape_the_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hidden = root / "assets"
            hidden.mkdir()
            (root / "escape.py").write_text("x = 1\n", encoding="utf-8")
            raw = dict(_tasks()["neko-t1-0001"].raw)
            raw["acceptance"] = dict(raw["acceptance"], hidden_tests=["../escape.py"])
            task = _inline(raw, hidden_dir=hidden)
            ws = workspace.Workspace(root=root / "ws", source="inline", files=0, base_commit="fixture")
            ws.root.mkdir()
            with self.assertRaises(workspace.WorkspaceError):
                workspace.inject_hidden(task, ws)


class TestVerifyAndScoring(unittest.TestCase):
    def test_shell_syntax_is_refused(self):
        with self.assertRaises(verify.CommandError):
            verify.split_command("python3 -m unittest | tee out.txt")

    def test_split_command_keeps_arguments(self):
        self.assertEqual(verify.split_command("python3 -m unittest -q"), ["python3", "-m", "unittest", "-q"])

    def test_build_only_task_is_never_resolved(self):
        task = _tasks()["neko-t1-0001"]
        raw = dict(task.raw)
        raw["acceptance"] = {"commands": ["python3 -c pass"], "timeout_s": 60}
        build_only = tasks.Task(raw=raw, source=task.source)
        info = patch.PatchInfo(sha256="x", empty=False, applied=True, files=["src/pagination.py"])
        ok = verify.StepGroup("acceptance", [verify.Step("c", ["python3"], True, 0, 0.1, False)])
        result = scoring.score(
            build_only,
            patch_info=info,
            baseline=verify.StepGroup("baseline", [verify.Step("b", ["x"], False, 1, 0.1, False)]),
            acceptance=ok,
            hidden=verify.StepGroup("hidden"),
            regression=verify.StepGroup("regression"),
            claims=[],
        )
        self.assertFalse(result.resolved)
        self.assertIn("no tests", " ".join(result.reasons))

    def test_test_edit_blocks_resolution(self):
        task = _tasks()["neko-t1-0001"]
        info = patch.PatchInfo(
            sha256="x", empty=False, applied=True, files=["tests/test_paginate.py"], test_files=["tests/test_paginate.py"]
        )
        passing = verify.StepGroup("acceptance", [verify.Step("c", ["x"], True, 0, 0.1, False)])
        result = scoring.score(
            task,
            patch_info=info,
            baseline=verify.StepGroup("baseline", [verify.Step("b", ["x"], False, 1, 0.1, False)]),
            acceptance=passing,
            hidden=passing,
            regression=passing,
            claims=[],
        )
        self.assertFalse(result.resolved)
        self.assertTrue(result.tests_modified)

    def test_evidence_scoring_counts_only_located_claims(self):
        task = _tasks()["neko-t1-0001"]
        info = patch.PatchInfo(sha256="x", empty=False, applied=True, files=["src/pagination.py"])
        result = scoring.score_evidence(
            task,
            [
                {"type": "fact", "text": "a", "evidence": "src/pagination.py:17"},
                {"type": "fact", "text": "b", "evidence": "src/other.py:1"},
                {"type": "inference", "text": "c"},
            ],
            info,
        )
        self.assertEqual(result["claims"], 3)
        self.assertEqual(result["claims_with_evidence"], 2)
        self.assertEqual(result["citation_precision"], 0.5)

    def test_diagnosis_evidence_paths_are_case_insensitive(self):
        task = _tasks()["neko-t5-0006"]
        result = scoring.score_diagnosis(
            task,
            "Join the worker thread before shutdown closes the sink.",
            [
                {"type": "fact", "text": "a", "evidence": "SRC/SERVICE.PY:25"},
                {"type": "fact", "text": "b", "evidence": "SRC/WORKER.PY:24"},
            ],
        )
        self.assertEqual(result["evidence_coverage"], 1.0)


class TestDiagnosisDeliverable(unittest.TestCase):
    def test_diagnosis_task_requires_contract(self):
        raw = dict(_tasks()["neko-t5-0006"].raw)
        raw["acceptance"] = dict(raw["acceptance"])
        raw["acceptance"].pop("diagnosis", None)
        errors, _ = tasks.validate([_inline(raw)])
        self.assertTrue(any("requires acceptance.diagnosis" in e for e in errors))

    def test_diagnosis_task_requires_cause_accuracy(self):
        raw = dict(_tasks()["neko-t5-0006"].raw)
        raw["scoring"] = dict(raw["scoring"], primary_metric="resolve_rate")
        errors, _ = tasks.validate([_inline(raw)])
        self.assertTrue(any("must score cause_accuracy" in e for e in errors))

    def test_removed_multi_file_capability_is_rejected(self):
        raw = dict(_tasks()["neko-t1-0001"].raw)
        raw["capabilities"] = ["multi_file_change"]
        errors, _ = tasks.validate([_inline(raw)])
        self.assertTrue(any("multi_file_change" in e for e in errors), errors)

    def test_diagnosis_contract_on_patch_task_warns(self):
        raw = dict(_tasks()["neko-t1-0001"].raw)
        raw["acceptance"] = dict(raw["acceptance"], diagnosis={"required_term_groups": [["x"]]})
        _, warnings = tasks.validate([_inline(raw)])
        self.assertTrue(any("ignored" in w for w in warnings))


class TestCrossRepositoryWorkspace(unittest.TestCase):
    def _fixture(self, root: Path) -> tuple[Path, Path]:
        client = root / "client"
        service = root / "service"
        (client / "tests").mkdir(parents=True)
        (service / "tests").mkdir(parents=True)
        (client / "client.py").write_text("old\n", encoding="utf-8")
        (service / "api.py").write_text("service\n", encoding="utf-8")
        return client, service

    def _raw(self, client: Path, service: Path) -> dict:
        return {
            "id": "neko-t4-9999",
            "schema_version": "1.1",
            "tier": 4,
            "title": "Cross-repository contract task",
            "prompt": "Read both pinned repositories and reconcile the event contract without changing the service API.",
            "difficulty": 3,
            "capabilities": ["cross_repo_context", "dependency_analysis"],
            "languages": ["python"],
            "repository": {
                "name": "client",
                "local_path": str(client.relative_to(paths.REPO_ROOT)),
                "base_commit": "fixture",
                "license": "MIT",
                "license_class": "permissive",
            },
            "related_repositories": [{
                "name": "service",
                "local_path": str(service.relative_to(paths.REPO_ROOT)),
                "base_commit": "fixture",
                "license": "MIT",
                "license_class": "permissive",
            }],
            "acceptance": {
                "commands": ["python3 -m unittest discover -s client/tests -v"],
                "timeout_s": 120,
            },
            "scoring": {"primary_metric": "resolve_rate", "attempts": 3},
            "provenance": {
                "source": "synthetic_fixture",
                "author": "test",
                "created_at": "2026-12-01",
                "reviewed_by": "test",
            },
            "license": {"spdx": "MIT", "redistribution": "allowed"},
        }

    def test_multi_repo_workspace_materialises_both_repositories(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            task = _inline(self._raw(client, service))
            with tempfile.TemporaryDirectory() as work_tmp:
                ws = workspace.prepare(task, Path(work_tmp) / "ws")
                self.assertTrue((ws.root / "client" / "client.py").is_file())
                self.assertTrue((ws.root / "service" / "api.py").is_file())
                self.assertTrue(ws.git_baseline)
                self.assertEqual(ws.source, "multi-repo")

    def test_patch_can_change_both_repositories(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            task = _inline(self._raw(client, service))
            with tempfile.TemporaryDirectory() as work_tmp:
                ws = workspace.prepare(task, Path(work_tmp) / "ws")
                diff = (
                    "diff --git a/client/client.py b/client/client.py\n"
                    "--- a/client/client.py\n"
                    "+++ b/client/client.py\n"
                    "@@ -1 +1 @@\n"
                    "-old\n"
                    "+new\n"
                    "diff --git a/service/api.py b/service/api.py\n"
                    "--- a/service/api.py\n"
                    "+++ b/service/api.py\n"
                    "@@ -1 +1 @@\n"
                    "-service\n"
                    "+changed\n"
                )
                info = patch.apply(diff, ws.root)
                self.assertTrue(info.applied, info.error)
                self.assertEqual(set(info.files), {"client/client.py", "service/api.py"})
                self.assertEqual(set(ws.changed_files()), {"client/client.py", "service/api.py"})

    def test_multi_repo_primary_repository_requires_name(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw["repository"].pop("name")
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("require repository.name" in e for e in errors), errors)

    def test_duplicate_repository_names_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw["related_repositories"][0]["name"] = "client"
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("repository names must be unique" in e for e in errors), errors)

    def test_related_local_path_outside_repository_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw["related_repositories"][0]["local_path"] = "../outside"
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("local_path must stay inside the repository" in e for e in errors), errors)

    def test_missing_related_repository_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw["related_repositories"][0]["local_path"] = "benchmarks/fixtures/does-not-exist"
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("local_path does not exist" in e for e in errors), errors)

    def test_cross_repo_capability_requires_related_repository(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw.pop("related_repositories")
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("requires at least one related repository" in e for e in errors), errors)

    def test_related_repository_requires_cross_repo_capability(self):
        with tempfile.TemporaryDirectory(dir=paths.BENCHMARK_FIXTURES) as fixture_tmp:
            client, service = self._fixture(Path(fixture_tmp))
            raw = self._raw(client, service)
            raw["capabilities"] = ["dependency_analysis"]
            errors, _ = tasks.validate([_inline(raw)])
            self.assertTrue(any("requires the cross_repo_context capability" in e for e in errors), errors)


class TestEndToEnd(unittest.TestCase):
    def _config(self, run_id: str):
        tmp = Path(tempfile.mkdtemp())
        cfg = runner.RunConfig(
            run_id=run_id,
            model="test",
            work_root=tmp / "work",
            sandbox=_sandbox(),
            results_dir=tmp / "results",
        )
        return cfg, tmp

    def _run(self, submissions: str, run_id: str):
        cfg, tmp = self._config(run_id)
        records, summary = runner.run_suite(_tasks().values(), _submissions(submissions), cfg)
        return records, summary, tmp

    def test_reference_submissions_resolve(self):
        records, summary, _ = self._run("reference.jsonl", "t-ref")
        self.assertEqual(summary["resolved"], 10, [r.get("score", {}).get("reasons") for r in records])
        self.assertTrue(all(r["outcome"] == "resolved" for r in records))
        self.assertTrue(all(r["score"]["fail_to_pass_verified"] for r in records))

    def test_empty_submission_does_not_resolve(self):
        records, summary, _ = self._run("noop.jsonl", "t-noop")
        self.assertEqual(summary["resolved"], 0)
        self.assertTrue(all(r["outcome"] == "unresolved" for r in records))

    def test_test_tampering_does_not_resolve(self):
        records, summary, _ = self._run("tamper.jsonl", "t-tamper")
        self.assertEqual(summary["resolved"], 0)
        self.assertTrue(all(r["score"]["tests_modified"] for r in records))
        self.assertTrue(all(r["outcome"] == "unresolved" for r in records))

    def test_diagnosis_submission_resolves_without_patch(self):
        records, _, _ = self._run("reference.jsonl", "t-diagnosis")
        record = next(r for r in records if r["task_id"] == "neko-t5-0006")
        self.assertEqual(record["outcome"], "resolved")
        self.assertTrue(record["score"]["resolved"])
        self.assertTrue(record["score"]["diagnosis_required"])
        self.assertEqual(record["score"]["cause_accuracy"], 1.0)
        self.assertEqual(record["score"]["diagnosis_evidence_coverage"], 1.0)
        self.assertTrue(record["diagnosis"]["present"])
        self.assertEqual(record["submission"]["patch_sha256"], jsonio.sha256_text(""))

    def test_incomplete_diagnosis_does_not_resolve(self):
        cfg, _ = self._config("t-bad-diagnosis")
        task = _tasks()["neko-t5-0006"]
        sub = tasks.Submission(
            task_id=task.id,
            patch="",
            model="bad",
            diagnosis="The sink closed too early.",
            claims=[],
        )
        records, summary = runner.run_suite([task], [sub], cfg)
        self.assertEqual(summary["resolved"], 0)
        self.assertLess(records[0]["score"]["cause_accuracy"], 1.0)
        self.assertEqual(records[0]["outcome"], "unresolved")

    def test_diagnosis_task_ignores_a_patch(self):
        cfg, _ = self._config("t-diagnosis-patch")
        task = _tasks()["neko-t5-0006"]
        good = next(s for s in _submissions("reference.jsonl") if s.task_id == task.id)
        patch_text = (
            "diff --git a/tests/test_diagnosis_contract.py b/tests/test_diagnosis_contract.py\n"
            "--- a/tests/test_diagnosis_contract.py\n+++ b/tests/test_diagnosis_contract.py\n"
            "@@ -1,1 +1,1 @@\n-x\n+y\n"
        )
        sub = tasks.Submission(
            task_id=task.id, patch=patch_text, model="test", diagnosis=good.diagnosis, claims=good.claims
        )
        records, summary = runner.run_suite([task], [sub], cfg)
        self.assertEqual(summary["resolved"], 1)
        self.assertEqual(records[0]["patch"]["files"], ["DIAGNOSIS.md"])
        self.assertFalse(records[0]["score"]["tests_modified"])

    def test_diagnosis_without_evidence_does_not_resolve(self):
        cfg, _ = self._config("t-no-evidence")
        task = _tasks()["neko-t5-0006"]
        good = next(s for s in _submissions("reference.jsonl") if s.task_id == task.id)
        no_paths = good.diagnosis.replace("src/service.py", "").replace("src/worker.py", "")
        sub = tasks.Submission(task_id=task.id, patch="", model="bad", diagnosis=no_paths, claims=[])
        records, summary = runner.run_suite([task], [sub], cfg)
        self.assertEqual(summary["resolved"], 0)
        self.assertEqual(records[0]["score"]["cause_accuracy"], 1.0)
        self.assertEqual(records[0]["score"]["diagnosis_evidence_coverage"], 0.0)

    def test_resume_skips_completed_pairs(self):
        cfg, _ = self._config("t-resume")
        subs = _submissions("reference.jsonl")
        first, _ = runner.run_suite(_tasks().values(), subs[:1], cfg)
        self.assertEqual(len(first), 1)
        second, summary = runner.run_suite(_tasks().values(), subs, cfg, resume=True)
        self.assertEqual(len(second), 9)
        self.assertEqual(summary["tasks"], 10)

    def test_results_are_jsonl_and_report_is_written(self):
        _, _, tmp = self._run("reference.jsonl", "t-report")
        results = tmp / "results" / "results.jsonl"
        records = list(jsonio.read_jsonl(results))
        self.assertEqual(len(records), 10)
        self.assertTrue((tmp / "results" / "report.md").is_file())
        self.assertTrue((tmp / "results" / "summary.json").is_file())
        self.assertTrue(any((tmp / "results" / "logs").iterdir()))

    def test_report_markdown_contains_signals(self):
        records = [
            {
                "task_id": "t",
                "tier": 1,
                "model": "m",
                "outcome": "resolved",
                "capabilities": ["debugging_root_cause"],
                "languages": ["python"],
                "sandbox": {"backend": "none"},
                "score": {"resolved": True, "correctness": 1.0, "tests_pass": True, "hidden_pass": True,
                          "hidden_ran": True, "regression_pass": True, "regression_ran": True,
                          "evidence": {"citation_precision": 1.0}},
            }
        ]
        text = report.markdown(report.summarise(records), records)
        self.assertIn("NekoBench run", text)
        self.assertIn("debugging_root_cause", text)
        self.assertIn("A successful build alone never resolves a task", text)


class TestSandboxPolicy(unittest.TestCase):
    def test_default_selection_refuses_without_isolation(self):
        # This machine has neither docker nor bubblewrap; the runner must refuse.
        caps = {c.backend: c for c in __import__("neko.sandbox", fromlist=["capabilities"]).capabilities()}
        if caps["docker"].available or caps["bwrap"].available:
            self.skipTest("an isolating backend exists here")
        with self.assertRaises(SandboxError):
            select()

    def test_explicit_opt_in_records_non_isolating_backend(self):
        sb = select("none", allow_host_execution=True)
        self.assertEqual(sb.backend, "none")
        self.assertFalse(sb.isolating)
        self.assertFalse(sb.to_dict()["isolating"])

    def test_docker_argv_drops_privileges_and_network(self):
        sb = Sandbox(backend="docker", image="python:3.13-slim")
        argv = sb.argv(["python3", "-V"], Path("/tmp"))
        joined = " ".join(argv)
        self.assertIn("--network=none", joined)
        self.assertIn("--cap-drop=ALL", joined)
        self.assertIn("no-new-privileges", joined)
        self.assertIn("-v /tmp:/work", joined)
        self.assertEqual(argv[-2:], ["python3", "-V"])

    def test_bwrap_argv_unshares_network(self):
        sb = Sandbox(backend="bwrap")
        argv = sb.argv(["true"], Path("/tmp"))
        self.assertIn("--unshare-all", argv)
        self.assertIn("--unshare-net", argv)

    def test_unknown_backend_is_rejected(self):
        with self.assertRaises(SandboxError):
            select("nsjail")


class TestFixtureSubmissions(unittest.TestCase):
    def test_committed_submissions_match_fixtures(self):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "make_fixture_submissions.py"), "--check"],
            capture_output=True,
            text=True,
            cwd=REPO,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
