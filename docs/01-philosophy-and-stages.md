# 01 — Training Philosophy and Learning Stages

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §2–§3.

Stages S0–S5 are the backbone. Since v0.2 the backbone carries an additional sub-stage, **S2.5
(rejection fine-tuning)**, which consolidates SFT before preference optimisation; its rationale and the
full ordering argument live in [`12-training-lifecycle.md`](12-training-lifecycle.md), and the
technique-level analysis in [`11-training-techniques.md`](11-training-techniques.md). This chapter
describes what each stage must *achieve*; those two describe which techniques achieve it.

## 1. The capability thesis

Most "coding models" are trained to map a local context to a plausible continuation. That objective
rewards fluency, not engineering judgement, and it fails on exactly the tasks that matter here:

- the answer is not in the visible context but three modules away;
- the obvious patch compiles and passes the visible test but breaks an invariant elsewhere;
- the reported symptom is not the cause;
- two solutions are both valid and one is cheaper to maintain;
- the honest answer is "the evidence is insufficient".

Neko Code is therefore trained on **decisions plus evidence**, not on code continuations. The model
must be able to produce, for any nontrivial change, an audit trail of the form:

```
claim  -> type (fact | inference | unknown) -> evidence (path:line, command output, doc quote)
```

That single requirement drives the dataset design (trajectories carry evidence), the loss design
(mask what the environment said, learn what the model decided), the reward design (verify against
executable signals), and the benchmark design (score citations and calibration, not only pass rates).

## 2. Eight principles, restated operationally

| Principle | Operational test during data or evaluation review |
|-----------|---------------------------------------------------|
| P1 Evidence over recall | Can every nontrivial claim be traced to an artefact in the environment? |
| P2 Understand before modify | Does the trajectory reconstruct existing contracts before the first edit? |
| P3 Verification ladder | Was the strongest available check run, and is its result recorded? |
| P4 Explicit uncertainty | Are unknowns labelled, and is abstention available and rewarded? |
| P5 Behaviour preservation | Is there a pass-to-pass suite, and did it stay green? |
| P6 Repository as unit | Does the record reference a real repository at a pinned commit? |
| P7 Sovereign toolchain | Is every model, corpus, and judge openly licensed and locally runnable? |
| P8 Measured not assumed | Is every capacity or quality claim backed by a recorded run? |

## 3. Learning stages

### 3.1 S0 — Infrastructure (runs on the current CPU-only machine)

**Purpose.** Make the rest of the programme possible and reproducible without a GPU.

Deliverables:

1. Record schema and validator (this repository, executable today).
2. Benchmark task schema, harness skeleton, and at least one runnable task per tier.
3. Platform probe that records GPU name, VRAM, RAM, disk, and session behaviour on Colab and Kaggle.
4. Run registry: every experiment appends an immutable record (config hash, dataset hash, platform,
   GPU, duration, metrics).
5. Seed corpora inventory with licence classification.

**Exit gate.** Schemas frozen at v1; validator rejects each documented failure mode in tests; one
Tier 1 and one Tier 2 task execute end-to-end inside a sandbox with recorded results.

**Why this is not busywork.** Every later stage produces numbers that are only meaningful if the
harness, splits, and seeds are fixed first. Retrofitting reproducibility after a training run wastes
the run.

### 3.2 S1 — Domain adaptation (optional)

**Purpose.** Improve modelling of repository structure: long-range symbol dependencies, build-file
conventions, and technical prose.

**Method (if performed).** Continued pretraining on a *structured* corpus: file-level documents with
their import/include graph as a prefix, build manifests, and documentation, mixed with a replay slice
of general instruction data to avoid catastrophic forgetting.

**Risks.** Degradation of instruction-following; licence exposure of raw corpora; high token cost.
**Gate.** Only adopted if an S1→S2 ablation shows a gain on Tier 2+ beyond run-to-run noise. If the
chosen base model already handles repository context acceptably (D1/D3), S1 is skipped.

### 3.3 S2 — Supervised fine-tuning (core stage)

**Purpose.** Teach the investigation-and-change protocol end-to-end.

**Data.** Trajectories in the chosen representation (D4), covering all ten dataset families, with a
difficulty curriculum from single-file to repo-scale.

**Gate.** Tier 1–2 resolve rate improves over the base model by more than the measured noise band;
evidence-citation accuracy meets its target; no regression on a general instruction slice (guards
against over-specialisation).

### 3.4 S3 — Preference optimisation

**Purpose.** Sharpen decision quality where verification is weak: architecture choices, plan quality,
risk assessment, willingness to abstain.

**Data.** Pairs of trajectories for the same prompt: one that a reviewer or an executable signal
prefers, one that is plausible but defective (fixes the symptom, ignores a caller, deletes a test,
invents an API).

**Gate.** Preference win rate on held-out pairs improves *and* verifiable-tier scores do not drop.
A preference gain that costs verifiable performance is rejected.

### 3.5 S4 — Reinforcement learning

**Purpose.** Improve beyond imitation on tasks with executable verification.

**Precondition.** Verifier reliability ≥ 95 % on a hand-checked sample; reward-hacking probes exist
and pass; rollout infrastructure can run many attempts per prompt within a session.

**Gate.** Mean verifiable reward and independent benchmark score move together; hacking probes
(empty patch, test deletion, overfitting to visible tests) do not increase reward.

### 3.6 S5 — Continual, evaluation-driven iteration

**Purpose.** Keep the model current as languages, libraries, and our own benchmark evolve.

**Loop.** Refresh benchmark → refresh data → retrain from the last good checkpoint → re-evaluate →
promote or roll back. Every promotion requires a run record; every rollback records the failing tier.

## 4. Why this ordering

- **Data before model.** Choosing a base model before the evaluation exists guarantees an
  unfalsifiable decision (D1).
- **Imitation before preference.** Preference data is only informative if the model can already
  produce trajectories of the right shape.
- **Preference before RL.** RL on a model that cannot imitate the protocol spends rollouts learning
  basic format; DPO on existing trajectories is far cheaper per unit of improvement.
- **RL last.** RL is the most expensive and the most fragile stage: it can optimise the verifier
  instead of the capability.

## 5. What "understanding" means as a measurable target

The programme does not accept "the model seems to understand" as evidence. Understanding is
operationalised as the conjunction of:

1. **Localisation** — identifies the files and symbols that must change (measured: F1 against a
   reference change set).
2. **Contract recovery** — states the preconditions, invariants, and callers affected.
3. **Causal explanation** — names the mechanism of the defect, not the symptom.
4. **Transfer** — applies the same reasoning to a second, differently structured repository.
5. **Calibration** — abstains or flags uncertainty when evidence is insufficient, and is right about
   being uncertain.

Each is a scored dimension in [`06-evaluation.md`](06-evaluation.md).

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter. |
| 0.2 | Pointer to S2.5 and to the technique catalogue and lifecycle chapters. |
