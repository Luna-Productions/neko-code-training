"""Compare recorded benchmark results across models.

Reads NekoBench result files; it does not run models. A comparison is only as
good as the run records behind it, so every table states how many runs back it.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from neko import jsonio


def load_results(paths_in: list[Path]) -> list[dict]:
    records: list[dict] = []
    for path in paths_in:
        if path.is_dir():
            for results in sorted(path.glob("*/results.jsonl")):
                records.extend(jsonio.read_jsonl(results))
        elif path.is_file():
            records.extend(jsonio.read_jsonl(path))
    return records


def summarise(records: list[dict]) -> dict:
    per_model: dict[str, dict] = defaultdict(lambda: {"runs": 0, "resolved": 0, "correctness": [], "tiers": defaultdict(lambda: [0, 0])})
    for rec in records:
        model = rec.get("model", "unknown")
        bucket = per_model[model]
        bucket["runs"] += 1
        resolved = bool((rec.get("score") or {}).get("resolved"))
        bucket["resolved"] += int(resolved)
        bucket["correctness"].append(float((rec.get("score") or {}).get("correctness", 0.0)))
        tier = f"T{rec.get('tier', '?')}"
        bucket["tiers"][tier][0] += 1
        bucket["tiers"][tier][1] += int(resolved)

    out = {}
    for model, bucket in sorted(per_model.items()):
        out[model] = {
            "runs": bucket["runs"],
            "resolved": bucket["resolved"],
            "resolve_rate": round(bucket["resolved"] / bucket["runs"], 4) if bucket["runs"] else 0.0,
            "mean_correctness": round(sum(bucket["correctness"]) / max(len(bucket["correctness"]), 1), 4),
            "by_tier": {t: {"runs": n, "resolved": r, "rate": round(r / n, 4) if n else 0.0} for t, (n, r) in sorted(bucket["tiers"].items())},
        }
    return out


def markdown(summary: dict) -> str:
    lines = [
        "# Model comparison",
        "",
        "Derived from recorded NekoBench runs. A model with fewer than 3 runs per tier is underpowered:",
        "no difference is claimed from it (`public-docs/testing.md` section 6).",
        "",
        "| Model | Runs | Resolved | Rate | Mean correctness |",
        "|-------|------|----------|------|------------------|",
    ]
    for model, data in summary.items():
        lines.append(f"| {model} | {data['runs']} | {data['resolved']} | {data['resolve_rate']} | {data['mean_correctness']} |")
    lines += ["", "## Per tier", "", "| Model | Tier | Runs | Resolved | Rate |", "|-------|------|------|----------|------|"]
    for model, data in summary.items():
        for tier, tier_data in data["by_tier"].items():
            lines.append(f"| {model} | {tier} | {tier_data['runs']} | {tier_data['resolved']} | {tier_data['rate']} |")
    return "\n".join(lines) + "\n"
