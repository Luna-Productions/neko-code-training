# 12 — Training Lifecycle and Path Selection

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §3 and §8.
Technique-level analysis: [`11-training-techniques.md`](11-training-techniques.md).
Experiment protocol: [`13-experimental-standards.md`](13-experimental-standards.md).

## 1. The lifecycle in one sentence

Data and verification are built first; imitation teaches the protocol; verifier-filtered self-training
consolidates it; preference optimisation removes the failure modes that imitation cannot express; only
then, and only if it beats the cheaper stages, reinforcement learning against the verifier.

## 2. Stage graph

```mermaid
flowchart TB
    subgraph foundation["Foundation (CPU / no GPU)"]
        S0["S0 · schemas, validators,<br/>harness, probe, benchmark seed"]
    end
    subgraph data["Data"]
        CORPUS["Corpus inventory<br/>+ licence + dedup"]
        TRAJ["Trajectories<br/>human / history / synthetic"]
        VERIF["Verifier<br/>build · tests · regression · mutation"]
    end
    subgraph adapt["Domain adaptation (optional)"]
        S1["S1 · DAPT<br/>(only if S2 shows a domain gap)"]
    end
    subgraph imitate["Imitation"]
        S2["S2 · SFT<br/>protocol + evidence"]
        S25["S2.5 · RFT<br/>verifier-filtered self-samples"]
    end
    subgraph prefer["Preference"]
        S3["S3 · DPO / KTO / ORPO<br/>verifier-derived pairs"]
    end
    subgraph rl["Reinforcement"]
        S4["S4 · RLVR<br/>GRPO / RLOO"]
    end
    subgraph sustain["Sustain"]
        S5["S5 · continual loop<br/>replay + regression battery"]
    end

    S0 --> CORPUS --> S1
    S0 --> TRAJ
    S0 --> VERIF
    TRAJ --> S2
    S1 --> S2
    VERIF --> S25
    S2 --> S25
    S25 --> S3
    S3 --> S4
    VERIF --> S4
    S25 --> S4
    S4 --> S5
    S3 --> S5
    S5 -.->|"new data, new benchmark"| TRAJ
```

Read the graph as **hard prerequisites**, not suggestions:

| Stage | Hard prerequisite | Cannot start without |
|-------|-------------------|----------------------|
| S1 (DAPT) | S2 baseline exists | Evidence that S2 leaves a domain gap (D7) |
| S2 (SFT) | S0 harness + dataset v1 | A baseline number to beat |
| S2.5 (RFT) | S2 checkpoint + working verifier | Sandbox that executes model output |
| S3 (DPO/KTO) | S2.5 failures + pass/fail pairs | A policy that sometimes succeeds |
| S4 (RLVR) | Hardened verifier + measured rollout throughput | Reward–benchmark correlation evidence |
| S5 (continual) | A regression battery + replay slice | Rollback capability |

## 3. Why this order and not another

| Ordering claim | Reason |
|----------------|--------|
| SFT before RFT | RFT samples from the policy; an untrained policy produces nothing worth keeping, so the filter rejects almost everything and the stage costs `k×` for near-zero data. |
| RFT before DPO/KTO | Sampling for RFT produces both successes and failures. The failures are exactly the "rejected" half of a preference pair, so S3 data falls out of S2.5 for free. |
| DPO/KTO before RLVR | Preference optimisation is offline, single-GPU, and needs no rollout loop, yet it can suppress specific failure modes. RLVR is the most expensive and most gameable stage; it must justify itself against a cheaper alternative that already works. |
| RLVR after RFT, not instead of it | RFT is the offline baseline for the same reward. If GRPO cannot beat RFT at equal compute, the rollout infrastructure is not paying for itself and should not be built. |
| DAPT optional, before SFT | It is only worth its cost if the base model measurably lacks domain structure. Applied after SFT it destroys the behaviour it was meant to support. |
| Continual learning last, as a wrapper | It has no capability of its own; it preserves capabilities acquired elsewhere and requires a battery that only makes sense once there is something to regress. |

## 4. Candidate training paths

Four coherent paths. They are alternatives, not a ladder to climb blindly.

### Path A — Verifier-first, free-tier (recommended start)

```
S0 → SFT (QLoRA, 1–3B) → RFT → DPO/KTO on verifier pairs → [stop and measure]
```

| Property | Value |
|----------|-------|
| Prerequisites | S0 harness, dataset v1, sandbox verifier |
| Compute | Single free-tier GPU, many short sessions; 1–3 B parameters |
| Time to first signal | 2–4 sessions per stage |
| Expected gain | Largest gain per GPU-hour of any path; most of the achievable improvement |
| Main risk | Small base model caps ceiling; RFT saturation after 1–2 rounds |
| When to choose | Now. It is the only path that fits the current hardware. |

### Path B — Capability-first, paid burst

```
S0 → DAPT (repo-structured) → SFT (7B) → RFT → RLVR (GRPO) → distillation to small
```

| Property | Value |
|----------|-------|
| Prerequisites | Everything in A, plus a measured domain gap, plus a multi-GPU or rented budget |
| Compute | 10–100× Path A |
| Time to first signal | Weeks |
| Expected gain | Higher ceiling on T3–T5; the only path to strong repo-scale behaviour |
| Main risk | Cost; RLVR verifier gaming at scale; DAPT may not pay off |
| When to choose | After Path A saturates **and** the capability matrix shows a concrete blocker that money removes |

### Path C — Imitation-maximal

```
S0 → large synthetic + curated SFT → sequence-level distillation from a larger open model → stop
```

| Property | Value |
|----------|-------|
| Prerequisites | A strong open teacher, a generator, a verifier for filtering |
| Compute | Moderate (teacher inference dominates) |
| Expected gain | Fast early gains; plateaus at teacher quality |
| Main risk | Model collapse from self-generated data; inherits teacher errors; licence exposure |
| When to choose | As a **bootstrap** for pipeline work on small hardware — not as the programme's end state |

### Path D — RLHF-first (rejected)

```
S0 → SFT → human preference reward model → PPO → …
```

| Property | Value |
|----------|-------|
| Why it fails here | Human labels are the bottleneck; a learned reward is a weaker signal than a compiler for code; PPO's critic doubles memory; the verifier already measures what matters. |
| Verdict | Not pursued. Human judgement is used only for rubric calibration and spot-checks (D10). |

### 4.1 Comparison

| | Path A | Path B | Path C | Path D |
|---|---|---|---|---|
| Free-tier feasible | **Yes** | No | Partly | No |
| Teaches the protocol | Yes (SFT) | Yes | Partly | Yes |
| Learns from failures | Yes (S3) | Yes (S3+S4) | No | Yes |
| Verifier required | For RFT/S3 | Yes, hardened | For filtering | No |
| Ceiling on T3–T5 | Low–medium | High | Medium | Medium |
| Risk of reward gaming | Low | High | Low | High |
| Licence exposure | Low | Low | Medium | Low |
| Recommended | **Start here** | Later, if justified | Bootstrap only | No |

## 5. Recommended progression (the decision this chapter makes)

1. **S0 — finish the foundation.** Schemas, validators, probe, benchmark seed with one runnable task
   per tier, run-record validator. *Gate:* harness runs end to end; noise band measured.
2. **S2 — SFT on a small open model.** QLoRA, 1–3 B, dataset v1 (F1/F2/F4/F5/F6 at difficulty 1–3).
   *Gate:* T1 resolve rate beats base beyond the noise band.
3. **S2.5 — RFT.** `k = 4–8` samples per prompt, verifier filter, dedup, one round. *Gate:* pass@1
   improves at equal inference budget; hidden-test rotation shows the gain is not test-specific.
4. **S3 — DPO or KTO on verifier-derived pairs.** Head-to-head against ORPO if VRAM is the constraint.
   *Gate:* win rate on held-out pairs up, **no** regression on T1–T3, no length inflation.
5. **Stop and reassess.** Compute the marginal return of each next option: bigger base model (D1), DAPT
   (D7), distillation, or RLVR. Choose the cheapest option that moves the failing benchmark tier.
6. **S4 — RLVR pilot.** Only if S2.5/S3 plateau, the verifier passes its hardening audit, and rollout
   throughput is measured. *Gate:* reward and benchmark move together; hacking probes gain nothing.
7. **S5 — continual loop.** Every round: refresh data, retrain from the last good checkpoint, run the
   battery, promote or roll back.

### 5.1 Compute allocation (initial guidance)

| Bucket | Share | Rationale |
|--------|-------|-----------|
| Data construction + verification | 40 % | Cheapest lever with the highest variance in outcome |
| Evaluation and ablations | 20 % | Without it, every later result is uninterpretable |
| SFT (S2) | 20 % | Installs the capability |
| RFT + preference (S2.5, S3) | 15 % | Consolidation and failure suppression |
| RLVR (S4) | 5 %, only after gates | Must earn its budget against cheaper stages |

### 5.2 Measurable success criteria

Thresholds are **initial targets** to be recalibrated once the noise band is measured (`13` §6). A gate
that cannot be expressed as a number with a confidence interval is not a gate.

| Stage | Primary criterion | Guardrail criteria |
|-------|-------------------|--------------------|
| S0 | Every benchmark tier has ≥ 1 runnable task; validators reject all documented failure modes | Noise band ≤ 3 pp on T1 |
| S2 | T1 resolve rate **+8 pp** over base, CI excludes 0 | Instruction regression ≤ 2 pp; evidence citation ≥ 0.70 |
| S2.5 | Pass@1 **+5 pp** over S2 at equal inference budget | Pass@k flat or up; hidden-test delta ≥ 80 % of visible delta |
| S3 | Pair win rate **≥ 60 %** on held-out pairs | No T1–T3 regression > 2 pp; mean length growth ≤ 10 % |
| S4 | Reward–benchmark correlation **r ≥ 0.7** across rounds | All hacking probes blocked; no held-out repository regression |
| S5 | Battery pass rate **≥ 98 %** of previous generation | No capability down > 2 pp; rollback path tested |
| Any | Reproducible run record with config + dataset hashes | Resource measurements recorded per platform |

## 6. Lifecycle failure modes

| Failure | Symptom | Prevention |
|---------|---------|------------|
| RL before the verifier is trustworthy | Reward rises, benchmark falls | Gate S4 on the verifier audit (`11` §3.2) |
| Skipping RFT because RL "is the real thing" | Paying 10× for a gain RFT would have produced | RFT is the mandatory baseline for S4 |
| Preference data from unpaired guesses | Win rate improves, benchmark flat | Derive pairs from verifier outcomes, not intuition |
| Curriculum treated as a stage | Scheduling changes get their own "phase" and stall the programme | Curriculum is a property of S2, not a phase |
| DAPT attempted on a hunch | Weeks of compute for an unmeasured gain | D7 requires an ablation, not a belief |
| Distillation used to dodge capability work | Student matches teacher, teacher is mediocre | Distillation is compression or bootstrap, never a substitute |
| Continual loop without a battery | Silent decay discovered months later | Battery is a prerequisite for S5 |
| Every technique attempted at once | Nothing is attributable | One variable per run (`13` §2) |

## 7. What this lifecycle does not do

- It does not schedule paid compute. Any stage that exceeds the measured free-tier budget requires
  explicit authorisation (D16, [`07`](07-platforms-and-hardware.md) §8).
- It does not commit to a base model, size, or context length. Those remain D1–D3 and are decided on
  the evidence described in [`09`](09-open-decisions.md).
- It does not treat technique adoption as progress. A stage is complete when its gate is met, not when
  its code exists.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial lifecycle: stage graph, four paths, progression, gates, failure modes. |
