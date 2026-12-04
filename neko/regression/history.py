"""Checkpoint history and comparison.

Results are recorded per checkpoint, then compared capability by capability.
The promotion rule from public-docs/testing.md section 5 is enforced: no capability may drop
more than 2 percentage points. Small samples are reported as underpowered
instead of producing a confident verdict.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from neko import jsonio, paths

REGRESSION_THRESHOLD_PP = 2.0
MIN_TASKS_PER_CAPABILITY = 5
CHECKPOINT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def checkpoint_path(history_dir: Path, checkpoint: str) -> Path:
    """Resolve a checkpoint history file without allowing path traversal."""
    if not CHECKPOINT_NAME.fullmatch(checkpoint) or checkpoint in {".", ".."}:
        raise ValueError(f"invalid checkpoint name: {checkpoint!r}")
    return history_dir / f"{checkpoint}.json"


def summarise_run(run_dir: Path) -> dict:
    """Per-capability pass counts from a NekoBench run directory."""
    results = run_dir / "results.jsonl"
    if not results.is_file():
        raise FileNotFoundError(f"no results.jsonl in {run_dir}")
    per_cap: dict[str, dict] = {}
    for rec in jsonio.read_jsonl(results):
        resolved = bool((rec.get("score") or {}).get("resolved"))
        for cap in rec.get("capabilities", []) or ["uncategorised"]:
            bucket = per_cap.setdefault(cap, {"tasks": 0, "passed": 0})
            bucket["tasks"] += 1
            bucket["passed"] += int(resolved)
    return {
        "run_id": run_dir.name,
        "source": str(results),
        "recorded_at": jsonio.utc_now(),
        "capabilities": {
            cap: {"tasks": data["tasks"], "passed": data["passed"],
                  "rate": round(data["passed"] / data["tasks"], 4) if data["tasks"] else 0.0}
            for cap, data in sorted(per_cap.items())
        },
    }


def record(checkpoint: str, run_dir: Path, history_dir: Path | None = None) -> Path:
    history_dir = history_dir or paths.REGRESSION_HISTORY
    history_dir.mkdir(parents=True, exist_ok=True)
    payload = summarise_run(run_dir)
    payload["checkpoint"] = checkpoint
    path = checkpoint_path(history_dir, checkpoint)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def compare(baseline: dict, candidate: dict, *, threshold_pp: float = REGRESSION_THRESHOLD_PP) -> dict:
    caps = sorted(set(baseline.get("capabilities", {})) | set(candidate.get("capabilities", {})))
    rows = []
    regressions = []
    for cap in caps:
        base = baseline.get("capabilities", {}).get(cap)
        cand = candidate.get("capabilities", {}).get(cap)
        if base is None or cand is None:
            rows.append({"capability": cap, "status": "not_comparable",
                         "reason": "missing from one checkpoint"})
            continue
        delta_pp = round((cand["rate"] - base["rate"]) * 100, 2)
        underpowered = min(base["tasks"], cand["tasks"]) < MIN_TASKS_PER_CAPABILITY
        if delta_pp < -threshold_pp:
            status = "regression"
            regressions.append(cap)
        elif delta_pp > threshold_pp:
            status = "improvement"
        else:
            status = "unchanged"
        rows.append({
            "capability": cap,
            "baseline_rate": base["rate"],
            "candidate_rate": cand["rate"],
            "delta_pp": delta_pp,
            "status": status,
            "underpowered": underpowered,
            "tasks": {"baseline": base["tasks"], "candidate": cand["tasks"]},
        })
    return {
        "baseline": baseline.get("checkpoint", "?"),
        "candidate": candidate.get("checkpoint", "?"),
        "threshold_pp": threshold_pp,
        "blocked": bool(regressions),
        "regressions": regressions,
        "underpowered": any(r.get("underpowered") for r in rows),
        "rows": rows,
    }


def markdown(result: dict) -> str:
    lines = [
        f"# Regression check: {result['baseline']} -> {result['candidate']}",
        "",
        f"Threshold: {result['threshold_pp']} pp. Promotion blocked: {'yes' if result['blocked'] else 'no'}.",
    ]
    if result["underpowered"]:
        lines.append("")
        lines.append("**Underpowered**: at least one capability has fewer than "
                     f"{MIN_TASKS_PER_CAPABILITY} tasks, so its delta is inside sampling noise.")
    lines += [
        "",
        "| Capability | Baseline | Candidate | Delta (pp) | Status | Tasks |",
        "|------------|----------|-----------|------------|--------|-------|",
    ]
    for row in result["rows"]:
        if row["status"] == "not_comparable":
            lines.append(f"| {row['capability']} | — | — | — | not comparable | — |")
            continue
        tasks = f"{row['tasks']['baseline']}/{row['tasks']['candidate']}"
        lines.append(
            f"| {row['capability']} | {row['baseline_rate']} | {row['candidate_rate']} | "
            f"{row['delta_pp']:+.2f} | {row['status']} | {tasks} |"
        )
    return "\n".join(lines) + "\n"
