"""Benchmark orchestration: workspace, patch, verification, scoring, persistence."""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from neko import jsonio, paths
from neko.bench import patch, report, scoring, verify, workspace
from neko.bench.tasks import Submission, Task
from neko.sandbox import Sandbox

TERMINAL = {"resolved", "unresolved", "patch_rejected", "no_signal", "timeout"}


@dataclass
class RunConfig:
    run_id: str
    model: str
    work_root: Path
    sandbox: Sandbox
    results_dir: Path
    allow_network: bool = False
    check_baseline: bool = True
    keep_workspaces: bool = False
    include_output: bool = False
    max_seconds: float | None = None


def run_one(task: Task, sub: Submission, cfg: RunConfig, workdir: Path) -> dict:
    started_at = jsonio.utc_now()
    t0 = time.monotonic()
    logs = cfg.results_dir / "logs" / f"{task.id}-a{sub.attempt}"
    logs.mkdir(parents=True, exist_ok=True)

    record: dict = {
        "run_id": cfg.run_id,
        "task_id": task.id,
        "tier": task.tier,
        "difficulty": task.raw.get("difficulty"),
        "deliverable": task.deliverable,
        "capabilities": task.capabilities,
        "languages": task.languages,
        "model": sub.model or cfg.model,
        "attempt": sub.attempt,
        "started_at": started_at,
        "sandbox": cfg.sandbox.to_dict(),
    }

    try:
        ws = workspace.prepare(task, workdir, allow_network=cfg.allow_network)
    except Exception as exc:  # noqa: BLE001 - workspace failures are infrastructure errors, not model failures
        record.update(
            {
                "outcome": "error",
                "error": f"workspace: {exc}",
                "finished_at": jsonio.utc_now(),
                "duration_s": round(time.monotonic() - t0, 3),
            }
        )
        return record

    timeout = task.timeout_s
    baseline = verify.StepGroup("baseline")
    if cfg.check_baseline:
        baseline = verify.run_group(cfg.sandbox, ws, task.acceptance["commands"], name="baseline", timeout_s=timeout)

    if task.deliverable == "diagnosis":
        diagnosis_text = sub.diagnosis.strip()
        info = patch.PatchInfo(
            sha256=jsonio.sha256_text(diagnosis_text),
            empty=not diagnosis_text,
            applied=bool(diagnosis_text),
            files=["DIAGNOSIS.md"] if diagnosis_text else [],
            insertions=len(diagnosis_text.splitlines()) if diagnosis_text else 0,
        )
        if diagnosis_text:
            (ws.root / "DIAGNOSIS.md").write_text(diagnosis_text + "\n", encoding="utf-8")
    else:
        info = patch.apply(sub.patch, ws.root)

    setup = verify.StepGroup("setup")
    acceptance = verify.StepGroup("acceptance")
    hidden = verify.StepGroup("hidden")
    regression = verify.StepGroup("regression")
    injected: list[str] = []

    if info.applied:
        setup = verify.run_group(
            cfg.sandbox, ws, task.acceptance.get("setup", []), name="setup", timeout_s=timeout
        )
        if setup.ok:
            acceptance = verify.run_group(
                cfg.sandbox, ws, task.acceptance["commands"], name="acceptance", timeout_s=timeout
            )
            injected = workspace.inject_hidden(task, ws)
            if injected:
                hidden = verify.hidden_group(task, cfg.sandbox, ws, injected, timeout)
            regression_commands = task.regression.get("commands", [])
            if regression_commands:
                regression = verify.run_group(
                    cfg.sandbox, ws, regression_commands, name="regression", timeout_s=timeout
                )

    score = scoring.score(
        task,
        patch_info=info,
        baseline=baseline,
        acceptance=acceptance,
        hidden=hidden,
        regression=regression,
        claims=sub.claims,
        diagnosis=sub.diagnosis,
    )

    timed_out = any(
        step.timed_out for group in (baseline, setup, acceptance, hidden, regression) for step in group.steps
    )
    if not info.applied and not info.empty:
        outcome = "patch_rejected"
    elif timed_out:
        outcome = "timeout"
    elif not score.test_signal_present:
        outcome = "no_signal"
    elif score.resolved:
        outcome = "resolved"
    else:
        outcome = "unresolved"

    for group in (baseline, setup, acceptance, hidden, regression):
        _write_logs(logs, group)

    record.update(
        {
            "outcome": outcome,
            "patch": info.to_dict(),
            "steps": {
                "baseline": baseline.to_dict(cfg.include_output),
                "setup": setup.to_dict(cfg.include_output),
                "acceptance": acceptance.to_dict(cfg.include_output),
                "hidden": hidden.to_dict(cfg.include_output),
                "regression": regression.to_dict(cfg.include_output),
            },
            "hidden_injected": injected,
            "score": score.to_dict(),
            "submission": sub.to_dict(),
            "diagnosis": {
                "present": bool(sub.diagnosis.strip()),
                "sha256": jsonio.sha256_text(sub.diagnosis.strip()),
                "chars": len(sub.diagnosis.strip()),
            },
            "workspace": {
                "source": ws.source,
                "files": ws.files,
                "git_baseline": ws.git_baseline,
                "changed_files": ws.changed_files(),
            },
            "logs": str(logs.relative_to(cfg.results_dir)) if logs.is_dir() else "",
            "finished_at": jsonio.utc_now(),
            "duration_s": round(time.monotonic() - t0, 3),
        }
    )

    if not cfg.keep_workspaces:
        shutil.rmtree(workdir, ignore_errors=True)
    return record


def _write_logs(logs: Path, group: verify.StepGroup) -> None:
    for index, step in enumerate(group.steps):
        body = f"$ {' '.join(step.argv)}\nexit={step.returncode} timed_out={step.timed_out}\n\n--- stdout ---\n{step.stdout}\n--- stderr ---\n{step.stderr}\n"
        (logs / f"{group.name}-{index}.log").write_text(body, encoding="utf-8")


def run_suite(
    tasks: list[Task],
    submissions: list[Submission],
    cfg: RunConfig,
    *,
    resume: bool = False,
    limit: int | None = None,
) -> tuple[list[dict], dict]:
    by_id = {t.id: t for t in tasks}
    cfg.results_dir.mkdir(parents=True, exist_ok=True)
    results_path = cfg.results_dir / "results.jsonl"

    existing: list[dict] = []
    done: set[tuple[str, int]] = set()
    if resume and results_path.exists():
        existing = list(jsonio.read_jsonl(results_path))
        done = {
            (r["task_id"], int(r.get("attempt", 1)))
            for r in existing
            if r.get("outcome") in TERMINAL
        }

    records: list[dict] = []
    started = time.monotonic()
    unknown: list[str] = []
    for index, sub in enumerate(submissions):
        if limit is not None and index >= limit:
            break
        if (sub.task_id, sub.attempt) in done:
            continue
        task = by_id.get(sub.task_id)
        if task is None:
            unknown.append(sub.task_id)
            continue
        if task.is_draft:
            records.append(
                {
                    "run_id": cfg.run_id,
                    "task_id": task.id,
                    "tier": task.tier,
                    "capabilities": task.capabilities,
                    "languages": task.languages,
                    "model": sub.model or cfg.model,
                    "attempt": sub.attempt,
                    "outcome": "error",
                    "error": "task is a draft and cannot be executed",
                    "started_at": jsonio.utc_now(),
                }
            )
            continue
        if not task.runnable:
            records.append(
                {
                    "run_id": cfg.run_id,
                    "task_id": task.id,
                    "tier": task.tier,
                    "capabilities": task.capabilities,
                    "languages": task.languages,
                    "model": sub.model or cfg.model,
                    "attempt": sub.attempt,
                    "outcome": "error",
                    "error": "task is not runnable (no local_path or url)",
                    "started_at": jsonio.utc_now(),
                }
            )
            continue
        if cfg.max_seconds and (time.monotonic() - started) > cfg.max_seconds:
            break
        workdir = cfg.work_root / f"{task.id}-a{sub.attempt}"
        record = run_one(task, sub, cfg, workdir)
        records.append(record)
        jsonio.append_jsonl(results_path, record)

    if unknown:
        raise ValueError(f"submissions reference unknown tasks: {sorted(set(unknown))}")

    all_records = existing + records
    summary = report.summarise(all_records)
    jsonio.write_json(cfg.results_dir / "summary.json", summary)
    (cfg.results_dir / "report.md").write_text(report.markdown(summary, all_records), encoding="utf-8")
    return records, summary


def default_work_root(run_id: str) -> Path:
    return paths.ensure_dir(paths.BENCHMARK_RESULTS / run_id / "work")
