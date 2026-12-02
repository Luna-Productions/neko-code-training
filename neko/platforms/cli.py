"""Command line interface: ``python -m neko.platforms``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from neko.platforms import runtime, store


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m neko.platforms", description="Platform runtime helpers")
    sub = ap.add_subparsers(dest="command", required=True)

    i = sub.add_parser("info", help="detect the current environment")
    i.add_argument("--workdir", type=Path, default=None)
    i.add_argument("--from-probe", type=Path, default=None)

    s = sub.add_parser("store", help="manage checkpoints")
    s.add_argument("action", choices=("list", "save", "verify", "prune"))
    s.add_argument("--root", type=Path, default=None)
    s.add_argument("--source", type=Path, default=None)
    s.add_argument("--name", default=None)
    s.add_argument("--step", type=int, default=None)
    s.add_argument("--notes", default="")
    s.add_argument("--keep", type=int, default=0)

    st = sub.add_parser("state", help="resumable benchmark state")
    st.add_argument("action", choices=("show", "mark", "reset"))
    st.add_argument("--root", type=Path, default=None)
    st.add_argument("--task", default=None)
    st.add_argument("--attempt", type=int, default=1)
    return ap


def _root(args) -> Path:
    if args.root:
        return args.root
    return runtime.detect().checkpoint_dir


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "info":
        env = runtime.from_probe(args.from_probe) if args.from_probe else runtime.detect(args.workdir)
        payload = env.to_dict()
        payload["budget_seconds"] = runtime.budget_seconds(env)
        print(json.dumps(payload, indent=2))
        return 0

    if args.command == "store":
        try:
            cs = store.CheckpointStore(_root(args))
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.action == "list":
            print(json.dumps([e.to_dict() for e in cs.list()], indent=2))
            return 0
        if args.action == "save":
            if not args.source or not args.name:
                print("error: --source and --name are required", file=sys.stderr)
                return 2
            entry = cs.save(args.source, args.name, step=args.step, notes=args.notes)
            print(json.dumps(entry.to_dict(), indent=2))
            return 0
        if args.action == "verify":
            if not args.name:
                print("error: --name is required", file=sys.stderr)
                return 2
            ok, reason = cs.verify(args.name)
            print(f"{'OK' if ok else 'FAIL'}: {args.name} {reason}")
            return 0 if ok else 1
        if args.action == "prune":
            removed = cs.prune(args.keep)
            print(json.dumps({"removed": removed}, indent=2))
            return 0

    if args.command == "state":
        cs = store.CheckpointStore(_root(args))
        if args.action == "show":
            print(json.dumps({"done": cs.done()}, indent=2))
            return 0
        if args.action == "mark":
            if not args.task:
                print("error: --task is required", file=sys.stderr)
                return 2
            cs.mark_done(args.task, args.attempt)
            print(f"marked {args.task}#{args.attempt}")
            return 0
        if args.action == "reset":
            cs.reset()
            print("state reset")
            return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
