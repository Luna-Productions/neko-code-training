# 05 — SFT and Reinforcement Learning Methodology

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §8.

---

# Part A — Supervised fine-tuning (S2)

## A1. Objective

Maximise the likelihood of the *decision tokens* in a trajectory, conditioned on the repository state
and the observations. The model is not trained to predict what the environment said; it is trained to
decide what to do next given what the environment said.

Formally, for a trajectory `τ = (o_0, a_0, o_1, a_1, …, o_n, a_n)` where `o` are observations
(tool output, file content, build logs) and `a` are model actions (searches, reads, plans, patches,
conclusions):

```
L(θ) = - Σ_{t} Σ_{j ∈ tokens(a_t)} log p_θ(a_t[j] | o_≤t, a_<t)
```

Loss is computed **only on action tokens**. This is the default (D5, provisional) because:

- observation tokens are not decisions and dominate token count (often 80–95 % of a trajectory);
- training on them encourages verbatim reproduction of tool output, including errors;
- masking them concentrates capacity on the behaviours we want to generalise.

The counter-argument — that predicting observations improves world-modelling — is real, and is why D5
stays open until an ablation exists.

## A2. Data format

Records from [`02-dataset-architecture.md`](02-dataset-architecture.md) are rendered into the training
serialisation chosen by D4:

- **Option (a) chat + tool calls:** standard messages with `tool_call` / `tool_result` parts. Maximum
  compatibility with existing stacks; evidence is prose.
- **Option (b) structured steps:** each step typed as `observe | search | read | understand |
  hypothesis | plan | patch | verify | conclude`, with `evidence_refs` and `claims`. Machine-checkable
  evidence, at the cost of a custom serialiser and template.

Records must render deterministically: the same record and template must produce byte-identical
training text, otherwise ablations are not comparable.

## A3. Curriculum

| Phase | Data mix | Rationale |
|-------|----------|-----------|
| C1 | Difficulty 1–2, single family, short trajectories | Learn the protocol and output shape cheaply |
| C2 | Difficulty 2–3, all families, mixture per §3.2 weights | Generalise across task types |
| C3 | Difficulty 3–4, long trajectories, multi-language | Learn scale and cross-module reasoning |
| C4 | Difficulty 4–5 + calibration/abstention tasks | Decision quality and honesty |

Shuffle within phases; never let one family occupy a full batch. Phase boundaries are set by measured
validation loss per family, not by step count.

## A4. Hyperparameters as hypotheses

Nothing below is a commitment. Each is a starting point to be replaced by measurement.

| Parameter | Starting value | Why |
|-----------|----------------|-----|
| Adaptation | QLoRA 4-bit, r=16–64, α=2r | Fits free-tier VRAM; full FT requires the S1/hardware decision |
| Sequence length | 8k initial, 16–32k if D3 permits | Trajectories are long; truncation must happen at step boundaries |
| Epochs | 1–3 | More epochs on a small curated corpus memorises |
| LR | 1e-4 (LoRA), cosine, 3 % warmup | Conventional; verify by sweep |
| Global batch | Largest that fits, gradient checkpointing on | Memory-bound |
| Precision | bf16 compute where supported, else fp16 + loss scaling | Hardware-dependent; verify, never assume |
| Packing | Pack across records, never across trajectories | Cross-trajectory packing leaks context |
| Truncation | Keep the head (task) and the tail (conclusion); drop middle observations | Preserves the decision structure |

## A5. Controls against degradation

1. **Replay slice.** 3–5 % general instruction/code data retained to prevent collapse of general
   ability.
2. **Held-out per family.** Validation split per family, not a single pooled split, so a regression in
   one family is visible.
3. **Format audits.** Sample generations after each checkpoint; check tool-call validity and claim
   labelling, not just loss.
4. **Contamination checks.** Run benchmark canary detection on every dataset manifest.

## A6. Reproducibility requirements

Each run records: git commit of this repo, dataset manifest hashes, template version, full config,
seed, platform (Colab/Kaggle/local), GPU model and VRAM, driver/CUDA/PyTorch versions, wall time, peak
memory, and final metrics. A run without these is not evidence (P8).

## A7. Rejection fine-tuning (S2.5)

The SFT objective, applied to the model's own successes. Technique-level analysis:
[`11`](11-training-techniques.md) §2.6. Mechanics only, here.

**Loop.**

1. Take a prompt set with verifiable acceptance (compile / target test / regression suite).
2. Sample `k` trajectories per prompt from the current checkpoint (`k = 4–8`; measure, do not guess).
3. Execute each in a fresh container. Keep trajectories that satisfy the full verifier, not only the
   target test: fail-to-pass **and** pass-to-pass (`11` §3.2).
4. Deduplicate survivors (normalised AST or diff hash) so one solution shape cannot dominate.
5. Fine-tune on survivors with the S2 pipeline, unchanged template, unchanged masking.
6. Evaluate with the battery and the benchmark, then decide whether a second round is justified.

**Parameters that matter.**

| Parameter | Guidance | Why |
|-----------|----------|-----|
| `k` | 4–8 | Below 4 the filter rejects nearly everything on hard prompts; above 8 the marginal yield per GPU-hour falls |
| Prompt difficulty | 1–4, weighted toward the model's *frontier* (≈ 20–60 % pass rate) | Prompts the model always solves teach nothing; prompts it never solves produce no survivors |
| Keep ratio | 20–50 % | A 95 % keep ratio means the filter is not filtering; a 5 % ratio means the prompts are too hard |
| Rounds | 1, then re-measure | Two rounds often saturate; more rounds risk collapse toward a narrow solution style |
| Replay | 3–5 % of S2 data | Prevents drift away from the demonstrated protocol |

**Diagnostics.** Compare pass@1 and pass@k. If pass@1 rises while pass@k is flat, RFT consolidated
existing ability (expected). If pass@k falls, diversity collapsed — reduce `k`-filtering aggressiveness
or add a diversity constraint.

**Anti-overfitting.** The sampling prompts and the evaluation tasks must be disjoint; hidden tests stay
outside the workspace; rotate the visible test subset between rounds. A gain that disappears under
rotation was test-specific.

**Cost.** Dominated by `k ×` inference plus container startup. Roughly an order of magnitude cheaper
than S4 for most of the gain, which is why S4 must beat it (`12` §3).

---

# Part B — Reinforcement learning (S4)

## B1. Why defer RL

RL optimises whatever the reward measures. If the verifier is weak, RL reliably finds the weakness:
deleting tests, special-casing inputs, or emitting an empty patch that makes a suite trivially green.
Imitation cannot exploit a verifier this way; RL can. Hence the precondition in §B6.

RL is also not the first tool that uses the verifier. RFT (§A7) filters with it, and S3 derives
preference pairs from it. Both are offline and cheaper. S4 is justified only when it beats them at
equal compute, which makes those stages mandatory baselines rather than optional preliminaries
([`12`](12-training-lifecycle.md) §3).

## B2. Reward design

Reward is a weighted sum of verifiable signals, computed in a sandbox:

| Component | Signal | Weight (initial) | Notes |
|-----------|--------|------------------|-------|
| Builds | Compiler/typechecker exit status | 0.20 | Cheapest gate; failure ends the episode with low reward |
| Target tests | Fail-to-pass tests pass | 0.35 | The core objective |
| Regression | Pass-to-pass tests still pass | 0.20 | Enforces P5; a regression subtracts |
| Static analysis | Lint/type/analyzer delta not worse than baseline | 0.10 | Prevents trading correctness for style |
| Patch discipline | Diff touches a plausible region; no test weakening | 0.10 | Detects the main hack |
| Explanation quality | Rubric (self-hosted judge) | 0.05 | Lowest weight; only where verification is weak |

Explicitly excluded: response length, formatting, comment count, "looks complete".

Reward shape: sparse terminal reward plus a small shaping term for verified intermediate progress
(build passes → tests improve). Shaping must be *verified*, never self-reported.

## B3. Reward hacking: known attacks and defences

| Attack | Defence |
|--------|---------|
| Deleting or weakening tests | Diff-level test-integrity check; hidden tests outside the workspace |
| Hardcoding expected outputs | Hidden variant inputs; property-based tests |
| Empty or trivial patch | Require the target test to transition red→green, not just green |
| Overfitting to visible tests | Held-out test subset revealed only at scoring |
| Editing the harness | Harness mounted read-only; execution in a fresh container per attempt |
| Reward farming via repeated attempts | Cap attempts per prompt; score the best verified attempt only |
| Explanation inflation | Rubric weight capped; judge calibrated against humans (D10) |

A hacking probe suite is mandatory before S4: each attack above is executed by a scripted agent, and
S4 is blocked while any probe gains reward.

## B4. Algorithm choice

| Option | Fit | Notes |
|--------|-----|-------|
| **GRPO / RLOO** (critic-free, group-relative) | Preferred for limited VRAM | Needs `k` rollouts per prompt (k ≥ 4); memory scales with k only through sequential generation |
| PPO with value head | Better sample efficiency, more memory | Requires a critic of comparable size; poor fit for single-GPU free tiers |
| DPO/ORPO (offline) | Not RL, but the pragmatic step | Runs before S4 and often removes the need for it |

Rollout cost dominates: with `k=8` attempts and ~30 s per attempt, one prompt needs ~4 min of wall
time. At free-tier session lengths this means **tens of prompts per session**, which is why S4 is
planned for later, larger hardware and why session-aware checkpointing is mandatory.

## B5. Rollout infrastructure

```
prompt batch -> N sandboxed attempts (parallel workers, per-attempt timeout)
             -> verifier (build, tests, regression, static, diff checks)
             -> reward vector -> advantage (group-relative) -> policy update
             -> checkpoint to external storage
```

Requirements: per-attempt resource caps (CPU, memory, wall clock), read-only harness, fresh container
per attempt, deterministic seeds for tests, and a hard failure path when the sandbox itself errors
(distinguish "model failed" from "environment failed" — otherwise reward is noise).

## B6. Preconditions to start S4

1. S2/S3 plateau on Tier 3–5 measured over ≥ 3 runs.
2. Verifier reliability ≥ 95 % on a hand-checked sample of 200 tasks.
3. All reward-hacking probes blocked.
4. Rollout throughput measured on both platforms and recorded in the capability matrix.
5. Reward–benchmark correlation study: does reward improvement predict independent benchmark
   improvement? If not, the reward is wrong.

## B7. Termination

S4 stops when independent benchmark score stops improving for two evaluation rounds, or when the
reward–benchmark correlation degrades (a sign of verifier exploitation).

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter. |
| 0.2 | Added A7 (rejection fine-tuning mechanics); B1 now states the RFT/preference baseline requirement for S4. |
