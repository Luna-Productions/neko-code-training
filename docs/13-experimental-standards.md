# 13 — Experimental Standards

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §3 (P8) and §8.
Metrics and benchmark design: [`06-evaluation.md`](06-evaluation.md).
Lifecycle gates: [`12-training-lifecycle.md`](12-training-lifecycle.md).
Machine-readable enforcement: [`../experiments/schema/run-record.schema.json`](../experiments/schema/run-record.schema.json),
[`../experiments/tools/validate_runs.py`](../experiments/tools/validate_runs.py).

This chapter makes the programme's results *comparable*. A training stage that cannot be compared to
its baseline is not evidence, and a gate that cannot be measured is a wish.

## 1. The experiment unit

One experiment = one **run record**:

```
(run_id, git_commit, config_sha256, dataset_manifest, base_model@revision,
 seed, platform, accelerator, probe, metrics, outcome)
```

Two runs are comparable only if everything except the varied factor is identical. If the dataset
manifest differs, it is a different experiment, not a variant.

## 2. Pre-registration

Before a run starts, write down:

1. **Hypothesis** — one sentence, falsifiable ("masking observations improves T1 resolve rate").
2. **Primary metric** and the exact evaluation set.
3. **Decision rule** — the effect size and confidence level that will count as a win.
4. **Stopping rule** — steps/time budget, and what happens on divergence.
5. **Baseline run id** — the run this will be compared against.

Post-hoc metric selection is how programmes convince themselves of improvements that do not exist.
The run record stores the pre-registration block, and `validate_runs.py` refuses a training run without
a baseline reference.

## 3. One variable per run

| Allowed variation | Everything else must be identical |
|-------------------|-----------------------------------|
| One hyperparameter, one data mixture component, one masking policy, one objective | Seed set, dataset manifest, template version, eval set, harness version, max steps |

Ablations that vary two things are not ablations. If two changes are inseparable (e.g. a new
representation requires a new template), run the pair twice: once with the old template, once with the
new one, holding the other fixed.

## 4. Evaluation before and after every stage

Mandatory protocol for any stage that changes weights:

```
eval(baseline_checkpoint) ──► train ──► eval(new_checkpoint) ──► delta report
```

1. Run the **same** harness, same tasks, same seeds on the pre-stage checkpoint. Store as `eval.before`.
2. Train.
3. Run the identical evaluation on the post-stage checkpoint. Store as `eval.after`.
4. Report per-tier and per-family deltas with confidence intervals, not a single aggregate.

A stage whose "after" evaluation was produced by a different harness version is invalid.

## 5. Capability regression battery

The benchmark measures whether the model improved. The battery measures whether it **broke**.

| Property | Value |
|----------|-------|
| Size | 45 tasks: 5 per capability (`SPECIFICATION.md` §4), stratified across the six primary languages |
| Difficulty | 1–2, deliberately easy, so failures indicate forgetting rather than capability limits |
| Runtime | ≤ 20 min on the smallest model in use |
| Frequency | After every stage, every checkpoint promotion, and every S5 round |
| Composition | Disjoint from NekoBench and from training data; repository-level holdout |

Promotion rule: **no capability may drop more than 2 pp** relative to the previous generation. A drop
larger than that blocks promotion regardless of benchmark gains.

The battery is the concrete defence against catastrophic forgetting (§10) and the reason S5 is safe.

## 6. Statistical decision rules

1. **Measure the noise band first.** Same config, ≥ 3 seeds, identical eval set. The gate margin must
   exceed this band. Until it is measured, no win smaller than 3 pp is claimed.
2. **Confidence intervals, not point estimates.** Report Wilson intervals for proportions.
3. **Paired comparison.** Compare models on identical task instances and report discordant pairs
   (McNemar-style). With `n = 100` independent tasks at `p ≈ 0.5`, the 95 % half-width is ≈ 10 pp; only
   pairing makes a 5 pp effect detectable.
4. **Minimum detectable effect** is stated with every result. A null result at `n = 40` means
   "underpowered", not "no effect".
5. **Multiple comparisons.** Tier-level wins are not promoted on one tier without correction; report the
   number of comparisons made.
6. **Length and verbosity guards.** Any preference stage reports mean output length; a win that comes
   with > 10 % length growth is re-examined before acceptance.

## 7. Contamination and leakage control

| Check | Cadence | Rule |
|-------|---------|------|
| Repository-level split | every dataset build | no repository in two splits (`validate_dataset.py`) |
| n-gram overlap | every manifest | training text must not share ≥ 13-gram runs with benchmark task text |
| Canary strings | every manifest | canaries present in training data must not appear in model outputs |
| Time slicing | every eval build | evaluation uses commits later than any training commit for that repository |
| Hidden-test rotation | every RL/RFT round | visible test subset changes; held-out subset stays private |
| Test-reuse budget | per model family | a public task may inform ≤ 3 training rounds before it is rotated out |
| Answer-key isolation | always | reference diffs and hidden tests live outside the workspace, mounted read-only at scoring |

## 8. Checkpointing and recovery

| Requirement | Detail |
|-------------|--------|
| Interval | every N steps (N chosen so that ≤ 10 % of a session's work is at risk) plus at stage end |
| Contents | model/adapter weights, optimizer state, LR scheduler, RNG state (python, numpy, torch, CUDA), dataloader position, global step, config hash |
| Selection | keep last, best-by-validation, and stage-final; never only "best" |
| Location | external storage (D12), never the ephemeral session disk alone |
| Resume test | once per config, resume from step `k`, verify loss continuity within tolerance |
| Naming | `{run_id}/{stage}/{step:07d}/` — no free-form names |

A run that cannot resume is a run that will be lost on a 12-hour session boundary.

## 9. Resource measurement

Recorded per run, per platform:

| Metric | Why |
|--------|-----|
| Accelerator name, VRAM, driver | Comparability; no GPU is assumed |
| Peak VRAM (measured, not estimated) | Sizing the next run |
| Tokens/s (train), samples/s (rollouts) | Time-to-completion prediction |
| GPU-seconds and wall time | Cost proxy for paid migration decisions |
| Session kills / OOM events | Evidence for the capability matrix |
| Data loaded (GB) | Storage planning |

These feed `platforms/CAPABILITY_MATRIX.md`. A run without resource measurements cannot be used to
justify a hardware decision.

## 10. Hardware-conditional configuration

The accelerator is measured at session start (`platforms/probe_env.py`), then a configuration rung is
selected. **Never assume a GPU; select from the measured rung.**

| Measured VRAM | Largest training config | Notes |
|---------------|-------------------------|-------|
| < 8 GB | 1 B QLoRA, seq 1 024, batch 1, grad-ckpt, r=8 | 7 B inference only, quantised |
| 8–12 GB | 1–3 B QLoRA, seq 2 048, r=16 | 7 B QLoRA only at seq ≤ 1 024 |
| 12–16 GB | 3 B QLoRA seq 4 096, or 7 B QLoRA seq 1 024–2 048 | The common free-tier case |
| 16–24 GB | 7 B QLoRA, seq 2 048–4 096, r=32 | Preferred for S2/S2.5 |
| 24–40 GB | 7 B QLoRA seq 8 192, or 13 B QLoRA seq 2 048 | |
| ≥ 80 GB / multi-GPU | 7 B full FT, or 13–34 B QLoRA | Requires authorisation (D16) |

Rules:

1. **Reduce sequence length before model size.** Model size dominates capability; context is recoverable
   through retrieval (`12` §3, D3).
2. **Never exceed 85 % of measured VRAM.** OOM at 90 % of a session is a wasted session.
3. **Predict before committing.** Measure tokens/s in the first 50 steps and extrapolate; abort if the
   projection exceeds 70 % of the session budget without a checkpoint boundary inside it.
4. **Record the rung.** The run record stores the chosen rung, so a future comparison knows whether a
   difference is algorithmic or hardware-driven.

These rungs are heuristics derived from the memory model in [`07`](07-platforms-and-hardware.md) §5 and
must be replaced by measured values as the capability matrix fills.

## 11. Artifact retention

| Artifact | Retention | Notes |
|----------|-----------|-------|
| Run record | permanent | append-only, in `experiments/registry.jsonl` |
| Resolved config + hash | permanent | the config *as resolved*, not as intended |
| Dataset manifest(s) | permanent | by hash |
| Probe JSON | permanent | per session |
| Training logs | 90 days local, permanent summary | summary = final metrics + curve samples |
| Evaluation predictions | permanent (small) | per task, enables re-scoring and error analysis |
| Checkpoints | last good + stage-final | external storage |

## 12. Failure is data

Aborted, OOM-killed, and diverged runs are recorded, not deleted. They are the only evidence for
session budgeting and for the "this rung does not fit" claim. A run removed from the registry is a
fabricated capability matrix.

## 13. Enforcement

`experiments/tools/validate_runs.py` checks the machine-checkable subset of this chapter:

- required fields and enums per stage/kind;
- `baseline_run_id` present for training kinds and resolvable in the registry;
- `eval.before` and `eval.after` present for weight-changing runs;
- resource block present for training kinds;
- unique `run_id`; `supersedes` targets exist;
- outcome-consistent fields (`completed` requires `finished_at` and non-empty metrics).

Prose rules that cannot be checked mechanically (pre-registration quality, one-variable discipline) are
reviewed at the gate, not automated. The validator is the floor, not the standard.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial standards: pre-registration, one-variable rule, battery, statistics, contamination cadence, checkpoint protocol, hardware rungs, enforcement. |
