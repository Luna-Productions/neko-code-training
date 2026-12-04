"""Command line interface: ``python -m neko.regression``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from neko import jsonio, paths
from neko.regression import battery, history


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m neko.regression", description="Capability regression battery")
    sub = ap.add_subparsers(dest="command", required=True)

    c = sub.add_parser("coverage", help="report how much of the 55-task battery exists")
    c.add_argument("--battery", type=Path, default=paths.REGRESSION_BATTERY)
    c.add_argument("--markdown", action="store_true")

    r = sub.add_parser("record", help="record a checkpoint's results from a benchmark run")
    r.add_argument("--run-dir", type=Path, required=True)
    r.add_argument("--checkpoint", required=True)
    r.add_argument("--history-dir", type=Path, default=paths.REGRESSION_HISTORY)

    m = sub.add_parser("compare", help="compare two recorded checkpoints")
    m.add_argument("--baseline", required=True)
    m.add_argument("--candidate", required=True)
    m.add_argument("--history-dir", type=Path, default=paths.REGRESSION_HISTORY)
    m.add_argument("--threshold-pp", type=float, default=history.REGRESSION_THRESHOLD_PP)

    s = sub.add_parser("show", help="print a recorded checkpoint")
    s.add_argument("--checkpoint", required=True)
    s.add_argument("--history-dir", type=Path, default=paths.REGRESSION_HISTORY)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "coverage":
        rows, errors, warnings = battery.coverage(battery.load(args.battery))
        if args.markdown:
            print(battery.markdown(rows, warnings))
        else:
            print(json.dumps({"coverage": [r.to_dict() for r in rows], "errors": errors,
                              "warnings": warnings}, indent=2))
        for warn in warnings:
            print(f"warning: {warn}", file=sys.stderr)
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1 if errors else 0

    if args.command == "record":
        try:
            path = history.record(args.checkpoint, args.run_dir, args.history_dir)
        except (FileNotFoundError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"recorded {args.checkpoint} -> {path}")
        return 0

    if args.command == "compare":
        try:
            base_path = history.checkpoint_path(args.history_dir, args.baseline)
            cand_path = history.checkpoint_path(args.history_dir, args.candidate)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        for path in (base_path, cand_path):
            if not path.is_file():
                print(f"error: no history for {path.stem}", file=sys.stderr)
                return 2
        result = history.compare(
            jsonio.read_json(base_path),  # type: ignore[arg-type]
            jsonio.read_json(cand_path),  # type: ignore[arg-type]
            threshold_pp=args.threshold_pp,
        )
        print(history.markdown(result))
        return 1 if result["blocked"] else 0

    if args.command == "show":
        try:
            path = history.checkpoint_path(args.history_dir, args.checkpoint)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if not path.is_file():
            print(f"error: no history for {args.checkpoint}", file=sys.stderr)
            return 2
        print(path.read_text(encoding="utf-8"))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
