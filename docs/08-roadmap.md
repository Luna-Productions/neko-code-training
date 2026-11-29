# 08 — Implementation Roadmap

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §11.

Durations are estimates for a single engineer working part-time. They are given to force sequencing
decisions, not as commitments. Every phase ends with a written result; a phase without a recorded
result is not complete.

## Phase P0 — Specification and infrastructure (weeks 1–2)

| Deliverable | Status |
|-------------|--------|
| `SPECIFICATION.md` + `docs/01`–`10` | done (v0.1) |
| Dataset record schema + validator | done |
| Benchmark task schema | done |
| Platform probe (Colab/Kaggle/local) | done |
| Capability matrix template | done |
| Seed examples for schema validation | done |

**Exit gate.** Validator passes its test suite; probe produces a JSON report on the local machine;
schemas frozen at v1.

**Deliberately not done here:** no training, no model selection, no agent runtime.

## Phase P1 — Corpus inventory and ingestion (weeks 3–5)

1. Candidate corpus inventory: repositories per primary language, with licence, size, buildability,
   test coverage, and activity. Store as `datasets/inventory.jsonl`.
2. Licence classification (D11 input): counts per class, with explicit list of strong-copyleft sources
   and the intended use (analysis-only vs. verbatim).
3. Ingestion pipeline: clone@pinned-commit → file inventory → symbol index → import/build graph →
   test inventory. Deterministic and resumable.
4. Secret/PII scan and dedup at corpus level before any record is built.

**Exit gate.** ≥ 200 candidate repositories classified; ≥ 50 build successfully in a container;
ingestion reproduces byte-identical indexes for the same commit.

**Risk being retired here.** "We cannot get buildable, licensed, test-bearing repositories at scale."

## Phase P2 — Benchmark seed and baseline evaluation (weeks 6–8)

1. Author 30 T1 and 20 T2 tasks from real commits, with hidden tests and regression suites.
2. Build the harness: sandbox, per-task timeouts, resumable result log, report generator.
3. Evaluate 2–3 candidate open base models (D1 evidence). Record platform, GPU, throughput.
4. Establish the **noise band**: same model, 3 seeds, identical eval set.

**Exit gate.** Harness runs end-to-end on both Colab and Kaggle; baseline numbers exist with
confidence intervals; D1 has evidence to close or narrow.

**Risk being retired here.** "We do not know whether free-tier evaluation is even feasible."

## Phase P3 — Dataset v1 and small-scale SFT (weeks 9–12)

1. Build dataset families F1, F2, F4, F5, F6 at difficulty 1–3, target ~2–5 M tokens total.
2. Ablate D5 (loss masking) and D4 (representation) on the smallest viable model.
3. First QLoRA SFT run on a 1–3 B model, sharded across sessions if needed.
4. Evaluate on the P2 benchmark; record the delta over baseline.

**Exit gate.** A trained checkpoint measurably beats its base model on T1, with the gain exceeding the
noise band; masking/representation ablations produce a recorded result.

**Risk being retired here.** "The pipeline cannot produce a model that learns anything."

## Phase P4 — SFT v1 at scale of the chosen base model (weeks 13–18)

1. Extend to difficulty 3–4, add F8 and F10, add calibration/abstention items.
2. Ablate D3 (context strategy) with retrieval vs. long-context vs. hybrid.
3. Train the chosen base model (per D1) with QLoRA; evaluate T1–T3.
4. Fix the top three failure modes found in error analysis; retrain.

**Exit gate.** S2 gate in [`01`](01-philosophy-and-stages.md) §3.3 is met; error analysis shows the
remaining failures are capability-limited, not pipeline-limited.

## Phase P4.5 — Rejection fine-tuning (weeks 19–21)

Inserted between SFT and preference optimisation because it is the cheapest way to consolidate what SFT
already taught, and because its failures become the rejected half of every S3 pair
([`12`](12-training-lifecycle.md) §3).

1. Stand up the sampling loop: `k = 4–8` trajectories per prompt, fresh container per attempt,
   verifier-filtered, deduplicated (`05` §A7).
2. Draw prompts from the model's frontier (≈ 20–60 % pass rate), disjoint from evaluation tasks.
3. One round; evaluate pass@1, pass@k, battery, and the benchmark.
4. Decide on a second round only if the keep ratio and pass@k say the model has not saturated.

**Exit gate.** Pass@1 improves at equal inference budget, the gain survives hidden-test rotation, and
the battery does not regress. If it does not, record the negative result and proceed to P5 — the failure
is evidence that SFT is data-limited rather than selection-limited.

## Phase P5 — Preference optimisation (weeks 22–27)

1. Build paired decision data: verifier-derived pass/fail pairs from P4.5, plus human-authored design
   pairs (F3, F9).
2. Calibrate the judge against human labels until κ ≥ 0.6 (D10) if judge-scored dimensions are used.
3. Run DPO/KTO (D8), with ORPO as the head-to-head alternative when VRAM is the constraint; evaluate
   preference win rate **and** verifiable tiers, and check output length.

**Exit gate.** Preference gain without verifiable-tier regression and without length inflation.

## Phase P6 — RLVR pilot (weeks 28+, contingent)

Blocked until all five preconditions in [`05`](05-sft-and-rl.md) §B6 are satisfied, the verifier passes
the audit in [`06`](06-evaluation.md) §12, and the stage can beat P4.5 at equal compute
([`12`](12-training-lifecycle.md) §3). Starts as a pilot on T2 only, with a small prompt budget and
GRPO/RLOO (D9), before any expansion.

## Cross-cutting work (all phases)

| Track | Cadence | Output |
|-------|---------|--------|
| Capability matrix | every GPU session | new probe row |
| Run registry | every experiment | immutable run record |
| Benchmark refresh | monthly | new tasks, contamination audit |
| Error analysis | after every training round | top failure modes + data fixes |
| Spec update | when a decision changes | registry + chapter change log |

## Technique adoption timeline

Which techniques enter when. "Deferred" means no work is scheduled until the stated trigger fires; it is
not a backlog item that quietly becomes a plan.

| Phase | Techniques in play | Trigger to proceed |
|-------|--------------------|--------------------|
| P0–P2 | Probe, schemas, validators, harness, baseline eval | Noise band measured; every tier runnable |
| P3 | SFT with QLoRA; curriculum ordering; multi-task mixture | S2 gate |
| P4 | Same, at the chosen base model's scale; ablations (D3, D4, D5) | Error analysis: remaining failures are capability-limited |
| P4.5 | Rejection fine-tuning; verifier hardening (D22) | Pass@1 gain that survives hidden rotation |
| P5 | DPO/KTO (or ORPO); RLAIF only for explanation dimensions (D21) | Win rate up, no verifiable regression |
| P6 | RLVR with GRPO/RLOO; reward-hacking probes | Reward–benchmark correlation ≥ 0.7 |
| P7 (S5) | Continual loop: replay (D20), battery, promotion rule | Each round reproducible and reversible |
| On trigger only | DAPT (D7 domain gap proven); distillation (D19 bootstrap or compression); contrastive retrieval (D23 measured bottleneck) | The named trigger, not enthusiasm |

## Explicitly out of scope until further notice

- Agent runtime, CLI, IDE integration, user interface.
- Platform automation beyond data collection and evaluation. GitHub is the current platform
  (D15); GitLab is deferred.
- Multi-node training.
- Model architecture research; the programme fine-tunes, it does not invent architectures.
- Any dependence on proprietary model APIs.

## Top risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Free-tier sessions too short for planned runs | High | Medium | Resumable sharding; size jobs from measured throughput |
| Verifier flakiness corrupts SFT labels and RL reward | Medium | High | Reference-solution flake testing; quarantine; environment-vs-model separation |
| Licence exposure from corpora | Medium | High | Licence classification gate (G3); analysis-only tier for copyleft |
| Reward hacking in S4 | High (if unmanaged) | High | Probe suite blocks S4; hidden tests; test-integrity checks |
| Overfitting to NekoBench | Medium | High | Private holdout; time slicing; canary audit |
| Base model too weak for repo-scale reasoning | Medium | High | D1 decided on evidence; D2 (size vs. tooling) revisited |
| Single-engineer bandwidth | High | Medium | Strict phase gates; "not now" list enforced |

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial roadmap P0–P6. |
