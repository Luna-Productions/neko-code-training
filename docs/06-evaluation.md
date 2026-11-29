# 06 — Evaluation and Benchmarking

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §9.
Task schema: [`../benchmarks/schema/task.schema.json`](../benchmarks/schema/task.schema.json).

## 1. Purpose

Evaluation is not a final report card. It is the control signal for the whole programme: it decides
whether a stage passes its gate, whether a base model is acceptable (D1), whether a reward is valid
(S4), and whether a new checkpoint is promoted (S5).

## 2. NekoBench tiers

| Tier | Name | Scope | Typical verification | Target tasks |
|------|------|-------|----------------------|--------------|
| **T1** | Single-unit | One file/function, complete context | Compile + unit tests | 300 |
| **T2** | Multi-file | 2–10 files, one project | Build + tests + regression | 250 |
| **T3** | Repo-scale | Whole project, deep dependencies, navigation required | Build + hidden tests + regression | 150 |
| **T4** | Architectural / cross-language | Design decisions, boundary changes, migrations | Rubric + build/tests on both sides | 100 |
| **T5** | Investigation | Diagnosis from artefacts; cause may be the only deliverable | Cause match + optional fix | 100 |

Tier definitions are cumulative in difficulty, not in kind: T3 tasks include T1-level edits inside a
repository whose relevant context is far from the entry point.

## 3. Metrics

### 3.1 Outcome metrics

| Metric | Definition | Applies to |
|--------|------------|-----------|
| Resolve rate | Task accepted by its verification signal | T1–T4 |
| pass@k | Probability ≥ 1 of k attempts resolves | T1–T3 |
| Regression rate | Fraction of tasks where a previously passing test now fails | T2–T4 |
| Cause accuracy | Predicted cause matches the reference cause (semantic match, human-verified) | T5 |
| Fix acceptance | Patch resolves the hidden failing test | T5 (when a fix is requested) |
| Build-first rate | Fraction of attempts that build before editing | all |

### 3.2 Process metrics

Outcome alone hides regressions in method. These are scored from the trajectory:

| Metric | Definition |
|--------|------------|
| Localisation F1 | Predicted vs. reference change set (file and symbol level) |
| Citation precision / recall | Correct citations / all citations; cited / reference evidence |
| Claim calibration | Agreement between stated confidence labels and ground truth |
| Abstention correctness | Correct abstentions minus incorrect abstentions on unanswerable items |
| Navigation efficiency | Tool calls and tokens per resolved task |
| Tool-call validity | Fraction of calls that are well-formed and executable |

### 3.3 Reporting unit

Every result is reported with: tier, metric, value, 95 % confidence interval, n, platform, base model,
checkpoint, dataset manifest, and date. A single number without these is not a result.

## 4. Calibration

Abstention is a first-class skill, so it needs a first-class metric:

- Build a set of items where the repository lacks the information needed to answer.
- Score with expected calibration error (ECE) over confidence buckets, plus a decision-theoretic score
  (correct abstentions − incorrect abstentions).
- A model that never abstains scores zero on the abstention component even if it is otherwise strong;
  a model that always abstains scores negative.

## 5. Statistical discipline

- **Noise band.** Before any gate is applied, measure run-to-run variation: same config, ≥ 3 seeds,
  same eval set. The gate margin must exceed this band.
- **Confidence intervals.** Report Wilson intervals for proportions. With n = 100, a 5 pp difference is
  inside the noise; the harness must refuse to declare a winner in that case.
- **Paired comparison.** Compare models on identical task instances, and report discordant pairs, not
  only aggregate means.
- **Multiple comparisons.** Tier-level wins are not promoted on a single tier without correction.

## 6. Contamination control

| Mechanism | Implementation |
|-----------|----------------|
| Repository-level holdout | Holdout repositories never appear in any training manifest |
| Time slicing | For training repositories, evaluation uses later commits only |
| Canary strings | Random tokens injected into training corpora; searched for in model outputs |
| Answer-key isolation | Reference diffs and hidden tests stored outside the workspace, mounted read-only at scoring |
| Public/private split | Public tasks in this repository for reproduction; private holdout for promotion decisions (D13) |
| Leak audit | Before every release, run n-gram overlap between training manifests and benchmark task text |

## 7. Harness design

```
bench run --tier T3 --model <ckpt> --tasks tasks/ --sandbox docker
  for each task:
    materialise repo@pinned-commit in a fresh container
    apply the model's patch
    run acceptance commands with per-command timeout
    run regression suite
    collect trajectory, diff, logs, metrics
  aggregate -> report.json + report.md
```

Requirements:

1. **Determinism.** Pinned commits, pinned toolchain images, pinned dependency lockfiles.
2. **Isolation.** Fresh container per task; no network unless the task declares it; CPU/memory/wall
   caps.
3. **Flake handling.** A task whose acceptance is flaky under repeated runs of the *reference*
   solution is quarantined, not counted.
4. **Environment-vs-model separation.** Sandbox failures are reported separately and never scored as
   model failures.
5. **Resumability.** Results are appended per task, so a Colab/Kaggle session timeout does not lose the
   run.

## 8. Task authoring rules

- One acceptance signal per task, declared in `acceptance`, plus optional regression suite.
- The task must be solvable: the reference solution passes, and the pre-state fails the target test.
- No task may depend on network access at scoring time unless vendored.
- Every task declares `difficulty`, `tier`, `languages`, `capabilities`, and `license`.
- Tasks derived from real commits include the parent commit and exclude the fix commit from the
  workspace.

## 9. Human review protocol

1. Two independent reviewers per rubric-scored task (T4) and per T5 cause judgement.
2. Disagreements resolved by a third reviewer; the case is recorded as a rubric ambiguity and the
   rubric is amended if the pattern repeats.
3. κ ≥ 0.6 required before a rubric dimension may be used as a reward component.
4. A random 2 % sample of automatically scored tasks is re-scored by a human each round to detect
   verifier drift.

## 10. Capability matrix

Beyond per-run results, maintain a standing table of what each environment can do, updated by the
platform probe: GPU model, VRAM, RAM, disk, measured tokens/s for a reference model, maximum session
length observed, and reliability of resume. This table is the evidence base for D1/D2/D9 and for
platform choice per experiment.

## 11. Stage-delta reporting

Every stage is evaluated twice with the same harness: on the pre-stage checkpoint and on the
post-stage checkpoint. The reported unit is the **delta**, per tier and per capability, never a bare
post-hoc score.

| Field | Meaning |
|-------|---------|
| `eval.before` | Metrics of the checkpoint the stage started from |
| `eval.after` | Metrics of the produced checkpoint |
| `delta` | `after − before` per tier, with confidence intervals |
| `battery` | Capability regression battery result (45 tasks, `13` §5) |
| `verdict` | `promote`, `hold`, or `reject`, decided by the pre-registered rule |

A stage that improved the benchmark while failing the battery is **not** promoted: the battery exists
because a benchmark gain bought with a capability loss is a net regression.

## 12. Verifier quality

Correctness rewards are only as good as the checks behind them. Before any verifier gates a training
stage (RFT filtering or RLVR), it must pass this audit, which is recorded as a run of kind `eval`:

| Check | Requirement |
|-------|-------------|
| Reference solution passes | 100 % of tasks |
| Broken variant fails | ≥ 95 % of seeded mutants are killed by the task's tests |
| Flakiness | < 2 % disagreement across 10 repeats; flaky tasks quarantined |
| Test-integrity | Harness detects modifications to test files and fixtures |
| Hidden-test availability | ≥ 30 % of each task's assertions held outside the workspace |
| Fail-to-pass semantics | A no-op patch cannot turn the suite green |

Mutation score is the key number: a task whose tests cannot kill trivial mutants cannot discriminate
between a real fix and a hardcoded one, and must not contribute reward. Design rules and anti-gaming
mechanics: [`11`](11-training-techniques.md) §3.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter; T1–T5, metrics, contamination controls. |
