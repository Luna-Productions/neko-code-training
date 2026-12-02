"""Command line interface: ``python -m neko.models``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from neko import paths
from neko.models import compare, feasibility, registry


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m neko.models", description="Base-model evaluation framework")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list registered candidates")
    v = sub.add_parser("validate", help="validate the candidate registry")
    v.add_argument("--registry", type=Path, default=paths.MODEL_CANDIDATES)

    f = sub.add_parser("feasibility", help="estimate what the measured environment can train")
    f.add_argument("--vram", type=float, default=None, help="measured VRAM in GB (omit for CPU only)")
    f.add_argument("--ram", type=float, default=15.0, help="measured RAM in GB")
    f.add_argument("--seq-len", type=int, default=2048)
    f.add_argument("--lora-r", type=int, default=16)
    f.add_argument("--markdown", action="store_true")

    c = sub.add_parser("compare", help="compare recorded benchmark results across models")
    c.add_argument("--results", nargs="+", type=Path, default=[paths.BENCHMARK_RESULTS])
    c.add_argument("--out", type=Path, default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    candidates = registry.load()

    if args.command == "list":
        for cand in candidates:
            print(f"{cand.id:32} {cand.params_b:5}B ctx={cand.context:6} {cand.raw.get('license', '?'):20} "
                  f"gated={cand.raw.get('gated', False)}")
        return 0

    if args.command == "validate":
        errors, warnings = registry.validate(candidates)
        for err in errors:
            print(f"ERROR   {err}")
        for warn in warnings:
            print(f"warning {warn}")
        print(f"\n{'FAIL' if errors else 'OK'}: {len(candidates)} candidates, {len(errors)} errors, {len(warnings)} warnings")
        return 1 if errors else 0

    if args.command == "feasibility":
        rows = feasibility.table(candidates, vram_gb=args.vram, ram_gb=args.ram, seq_len=args.seq_len, lora_r=args.lora_r)
        if args.markdown:
            print(feasibility.markdown(rows, vram_gb=args.vram, ram_gb=args.ram))
        else:
            print(json.dumps([row.to_dict() for row in rows], indent=2))
        return 0

    if args.command == "compare":
        records = compare.load_results(args.results)
        if not records:
            print("no benchmark results found; run python -m neko.bench run first", file=sys.stderr)
            return 2
        summary = compare.summarise(records)
        text = compare.markdown(summary)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(text)
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
