"""Aggregation and markdown reporting for a benchmark run."""

from __future__ import annotations

from collections import Counter, defaultdict

from neko import jsonio

OUTCOMES = ("resolved", "unresolved", "patch_rejected", "no_signal", "timeout", "error")


def summarise(records: list[dict]) -> dict:
    tiers: dict[str, dict] = defaultdict(lambda: {"n": 0, "resolved": 0})
    caps: dict[str, dict] = defaultdict(lambda: {"n": 0, "resolved": 0})
    langs: dict[str, dict] = defaultdict(lambda: {"n": 0, "resolved": 0})
    models: dict[str, dict] = defaultdict(lambda: {"n": 0, "resolved": 0, "correctness": []})
    outcomes: Counter = Counter()
    backends: Counter = Counter()

    for rec in records:
        outcome = rec.get("outcome", "error")
        outcomes[outcome] += 1
        backends[(rec.get("sandbox") or {}).get("backend", "unknown")] += 1
        resolved = bool((rec.get("score") or {}).get("resolved"))
        tier = f"T{rec.get('tier', '?')}"
        tiers[tier]["n"] += 1
        tiers[tier]["resolved"] += int(resolved)
        for cap in rec.get("capabilities", []):
            caps[cap]["n"] += 1
            caps[cap]["resolved"] += int(resolved)
        for lang in rec.get("languages", []):
            langs[lang]["n"] += 1
            langs[lang]["resolved"] += int(resolved)
        model = rec.get("model", "unknown")
        models[model]["n"] += 1
        models[model]["resolved"] += int(resolved)
        models[model]["correctness"].append(float((rec.get("score") or {}).get("correctness", 0.0)))

    total = len(records)
    resolved_total = sum(v["resolved"] for v in tiers.values())
    return {
        "run_id": records[0].get("run_id") if records else None,
        "tasks": total,
        "resolved": resolved_total,
        "resolve_rate": round(resolved_total / total, 4) if total else 0.0,
        "outcomes": dict(sorted(outcomes.items())),
        "sandboxes": dict(sorted(backends.items())),
        "by_tier": {k: _rate(v) for k, v in sorted(tiers.items())},
        "by_capability": {k: _rate(v) for k, v in sorted(caps.items())},
        "by_language": {k: _rate(v) for k, v in sorted(langs.items())},
        "by_model": {
            k: {**_rate(v), "mean_correctness": round(sum(v["correctness"]) / max(len(v["correctness"]), 1), 4)}
            for k, v in sorted(models.items())
        },
        "generated_at": jsonio.utc_now(),
    }


def _rate(bucket: dict) -> dict:
    n = bucket["n"]
    return {"n": n, "resolved": bucket["resolved"], "rate": round(bucket["resolved"] / n, 4) if n else 0.0}


def markdown(summary: dict, records: list[dict]) -> str:
    lines = [
        f"# NekoBench run `{summary.get('run_id')}`",
        "",
        (
            f"Generated {summary.get('generated_at')}. {summary['tasks']} task runs, "
            f"{summary['resolved']} resolved (rate {summary['resolve_rate']})."
        ),
        "",
        "## Outcomes",
        "",
        "| Outcome | Count |",
        "|---------|-------|",
    ]
    for name, count in summary["outcomes"].items():
        lines.append(f"| {name} | {count} |")

    lines += ["", "## By tier", "", "| Tier | Runs | Resolved | Rate |", "|------|------|----------|------|"]
    for tier, data in summary["by_tier"].items():
        lines.append(f"| {tier} | {data['n']} | {data['resolved']} | {data['rate']} |")

    lines += ["", "## By capability", "", "| Capability | Runs | Resolved | Rate |", "|------------|------|----------|------|"]
    for cap, data in summary["by_capability"].items():
        lines.append(f"| {cap} | {data['n']} | {data['resolved']} | {data['rate']} |")

    lines += [
        "",
        "## Per task",
        "",
        "| Task | Tier | Model | Outcome | Correctness | Tests | Hidden | Regression | Evidence | Cause |",
        "|------|------|-------|---------|-------------|-------|--------|------------|----------|-------|",
    ]
    for rec in records:
        sc = rec.get("score") or {}
        ev = sc.get("evidence") or {}
        lines.append(
            "| {task} | T{tier} | {model} | {outcome} | {corr} | {tests} | {hidden} | {regr} | {prec} | {cause} |".format(
                task=rec.get("task_id"),
                tier=rec.get("tier"),
                model=rec.get("model"),
                outcome=rec.get("outcome"),
                corr=sc.get("correctness", 0.0),
                tests="pass" if sc.get("tests_pass") else "fail",
                hidden=("pass" if sc.get("hidden_pass") else "fail") if sc.get("hidden_ran") else "n/a",
                regr=("pass" if sc.get("regression_pass") else "fail") if sc.get("regression_ran") else "n/a",
                prec=ev.get("citation_precision", 0.0),
                cause=(
                    sc.get("cause_accuracy")
                    if sc.get("diagnosis_required")
                    else "n/a"
                ),
            )
        )

    lines += [
        "",
        "## Notes",
        "",
        "- `resolved` requires acceptance, hidden and regression signals to agree, the unpatched repository to fail,",
        "  and no test files to be modified. A successful build alone never resolves a task.",
        "- Sandbox: " + ", ".join(f"{k} ({v})" for k, v in summary["sandboxes"].items()) + ".",
    ]
    return "\n".join(lines) + "\n"
