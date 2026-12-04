"""Command line interface: ``python -m neko.bench``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from neko import jsonio, paths
from neko.bench import report, runner, workspace
from neko.bench import tasks as taskmod
from neko.bench.verify import CommandError
from neko.sandbox import SandboxError, describe, select


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m neko.bench", description="NekoBench runner")
    sub = ap.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="validate task definitions and report coverage")
    v.add_argument("--tasks", nargs="+", type=Path, default=[paths.BENCHMARK_TASKS])
    v.add_argument("--require-runnable", action="store_true", help="treat non-runnable tasks as errors")
    v.add_argument("--json", action="store_true")

    r = sub.add_parser("run", help="execute submissions against tasks")
    r.add_argument("--tasks", nargs="+", type=Path, default=[paths.BENCHMARK_TASKS])
    r.add_argument("--submissions", type=Path, required=True)
    r.add_argument("--run-id", default=None)
    r.add_argument("--model", default="unknown")
    r.add_argument("--results-dir", type=Path, default=None)
    r.add_argument("--sandbox", choices=("auto", "docker", "bwrap", "none"), default="auto")
    r.add_argument("--allow-host-execution", action="store_true")
    r.add_argument("--allow-network", action="store_true", help="allow cloning repository urls")
    r.add_argument("--resume", action="store_true", help="skip task/attempt pairs already recorded")
    r.add_argument("--no-baseline", action="store_true", help="skip the fail-to-pass baseline run")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--max-seconds", type=float, default=None)
    r.add_argument("--keep-workspaces", action="store_true")
    r.add_argument("--include-output", action="store_true", help="embed stdout/stderr in the JSON record")
    r.add_argument("--image", default=paths.SANDBOX_IMAGE, help="container image for the docker backend")

    rp = sub.add_parser("report", help="regenerate summary and markdown for a finished run")
    rp.add_argument("--run-dir", type=Path, required=True)

    sub.add_parser("sandbox", help="show which isolation backends this machine offers")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "sandbox":
        print(describe())
        return 0

    if args.command == "validate":
        loaded = taskmod.load(args.tasks)
        errors, warnings = taskmod.validate(loaded, require_runnable=args.require_runnable)
        cov = taskmod.coverage(loaded)
        if args.json:
            print(json.dumps({"errors": errors, "warnings": warnings, "coverage": cov}, indent=2))
        else:
            for err in errors:
                print(f"ERROR   {err}")
            for warn in warnings:
                print(f"warning {warn}")
            print(
                f"\n{'FAIL' if errors else 'OK'}: {cov['total']} tasks "
                f"({cov['runnable']} runnable), {len(errors)} errors, {len(warnings)} warnings"
            )
            print("by tier: " + ", ".join(f"{k}={v}" for k, v in cov["by_tier"].items()))
            print("by capability: " + (", ".join(f"{k}={v}" for k, v in cov["by_capability"].items()) or "none"))
        return 1 if errors else 0

    if args.command == "report":
        results = args.run_dir / "results.jsonl"
        if not results.is_file():
            print(f"error: no results.jsonl in {args.run_dir}", file=sys.stderr)
            return 2
        records = list(jsonio.read_jsonl(results))
        summary = report.summarise(records)
        jsonio.write_json(args.run_dir / "summary.json", summary)
        (args.run_dir / "report.md").write_text(report.markdown(summary, records), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0

    # command == "run"
    try:
        sandbox = select(
            None if args.sandbox == "auto" else args.sandbox,
            allow_host_execution=args.allow_host_execution,
            image=args.image,
        )
    except SandboxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    loaded = taskmod.load(args.tasks)
    errors, _ = taskmod.validate(loaded, require_runnable=True)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    if not args.submissions.is_file():
        print(f"error: submissions not found: {args.submissions}", file=sys.stderr)
        return 2

    run_id = args.run_id or f"run-{jsonio.utc_now().replace(':', '').replace('-', '')}"
    results_dir = args.results_dir or (paths.BENCHMARK_RESULTS / run_id)
    cfg = runner.RunConfig(
        run_id=run_id,
        model=args.model,
        work_root=runner.default_work_root(run_id),
        sandbox=sandbox,
        results_dir=results_dir,
        allow_network=args.allow_network,
        check_baseline=not args.no_baseline,
        keep_workspaces=args.keep_workspaces,
        include_output=args.include_output,
        max_seconds=args.max_seconds,
    )

    try:
        records, summary = runner.run_suite(
            loaded,
            taskmod.load_submissions(args.submissions),
            cfg,
            resume=args.resume,
            limit=args.limit,
        )
    except (CommandError, workspace.WorkspaceError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"sandbox: {sandbox.backend} (isolating={sandbox.isolating})")
    print(f"run: {run_id} -> {results_dir}")
    print(
        f"records written: {len(records)} | tasks: {summary['tasks']} | "
        f"resolved: {summary['resolved']} ({summary['resolve_rate']})"
    )
    print("outcomes: " + ", ".join(f"{k}={v}" for k, v in summary["outcomes"].items()))
    print(f"report: {results_dir / 'report.md'}")
    return 1 if summary["outcomes"].get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
