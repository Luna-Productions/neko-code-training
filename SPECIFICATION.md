<p align="center">
  <img src="assets/logo.svg" alt="Neko Code" width="160">
</p>

# Neko Code — Training Specification

**Version:** 0.1 (draft for review)
**Status:** Methodology and preparation only. No model has been selected, trained, or evaluated yet.
**Repository:** `g3stavo73/neko-code-training` (GitHub)
**Training compute:** Google Colab + Kaggle Notebooks, complementary, free tier first (D16)
**Scope of this stage:** training philosophy, learning stages, dataset architecture, language
specialization, repository-level and investigative training, SFT and future RL methodology,
evaluation, hardware/platform strategy, roadmap, and an explicit registry of unresolved decisions.

This document is normative for the training programme. It is the entry point; each chapter in
[`docs/`](docs/) carries the depth. Where this document and a chapter disagree, this document wins
and the chapter is corrected.

---

## 1. What Neko Code is

Neko Code is intended to become an **independent programming intelligence** specialised in
large-scale software engineering: reading unfamiliar repositories, understanding existing
implementations, investigating defects to their root cause, and making correct multi-file changes
across several languages and build systems.

It is **not** a chat interface that emits plausible code. The distinguishing requirement is
*understanding before acting*: every change must be justified by evidence taken from the repository,
the toolchain, and the documentation, and every claim must be separable into confirmed fact,
inference, and unknown.

## 2. Design principles

These principles constrain every later decision. Any proposal that violates one of them must be
rejected or the principle must be formally amended (see §12).

| ID | Principle | Consequence for training |
|----|-----------|--------------------------|
| **P1** | *Evidence over recall.* Engineering claims are grounded in artefacts the model can point to. | Trajectories must contain retrievable evidence (paths, symbols, command output). Evaluation scores citation coverage, not just final answers. |
| **P2** | *Understand before modify.* Reconstruction of existing intent and contracts precedes any edit. | Tasks are structured so that the patch is the last step of a documented investigation, not the first output. |
| **P3** | *Verification ladder.* Prefer the strongest available signal: compiler/typechecker > test suite > static analysis > mutation/property tests > rubric review. | Reward and evaluation weight signals by strength; rubric-only rewards are the last resort. |
| **P4** | *Explicit uncertainty.* "Unknown" is a valid, rewarded output. | Calibration and abstention tasks are part of training and of the benchmark. |
| **P5** | *Behaviour preservation.* A change that fixes one thing and silently breaks another is a failure. | Pass-to-pass regression suites are mandatory wherever tests exist. |
| **P6** | *Repository as the unit of learning.* The atom is `repository + task + evidence trail`, never an isolated snippet. | Dataset records are repository-anchored and split by repository. |
| **P7** | *Sovereign toolchain.* No dependence on proprietary AI APIs or proprietary teacher models. | All data generation, judging, and reward computation uses open models, open corpora, and deterministic tooling. |
| **P8** | *Measured, not assumed.* Capabilities and limits are measured before they are relied upon. | Platform capacity, base-model choice, and reward validity each require recorded measurements. |

## 3. Learning stages

Training is staged so that each stage is only attempted after its predecessor produces a measurable
capability. Stages are gated, not merely sequential.

```mermaid
flowchart LR
    S0["S0<br/>Data &amp; eval<br/>infrastructure<br/>(no GPU)"]
    S1["S1<br/>Domain<br/>adaptation<br/>(optional)"]
    S2["S2<br/>SFT on<br/>investigative<br/>trajectories"]
    S3["S3<br/>Preference<br/>optimisation<br/>(DPO/ORPO)"]
    S4["S4<br/>RL with<br/>verifiable<br/>rewards"]
    S5["S5<br/>Continual,<br/>eval-driven<br/>iteration"]

    S0 -->|"harness runs<br/>end to end"| S1
    S1 -->|"ablation gain<br/>or skipped"| S2
    S2 -->|"beats base model<br/>beyond noise"| S3
    S3 -->|"no verifiable<br/>regression"| S4
    S4 -->|"reward tracks<br/>benchmark"| S5
```

| Stage | Purpose | Compute class | Exit gate |
|-------|---------|---------------|-----------|
| **S0** | Dataset pipeline, schemas, validators, benchmark harness, platform probes. | CPU only (current environment) | Schemas frozen; validators tested; ≥1 seed task per benchmark tier executes end-to-end in a sandbox. |
| **S1** | Optional continued pretraining on repository-structured code and technical prose to improve domain and long-range dependency modelling. | Single mid-range GPU, or deferred | Ablation shows a measurable gain over S2-without-S1 on Tier 2+ tasks. Skipped if the base model already scores adequately. |
| **S2** | Supervised fine-tuning on investigative trajectories: observe → investigate → understand → plan → change → verify. | Single GPU, QLoRA minimum | Benchmark resolve rate on Tier 1–2 beats base model by a margin that exceeds run-to-run noise; evidence-citation accuracy ≥ target. |
| **S3** | Preference optimisation on paired engineering decisions (good vs. plausible-but-wrong). | Single GPU | Win rate on held-out decision pairs ≥ target, with no regression on verifiable tiers. |
| **S4** | RL on tasks with executable verification (compile/test/regression). | Multi-GPU or many parallel rollouts | Reward correlates with independent benchmark score; reward-hacking probes fail to inflate reward. |
| **S5** | Continuous loop: benchmark refresh, data refresh, retrain, re-evaluate. | Mixed | Each iteration documented with a reproducible run record. |

Full detail, including inputs/outputs and per-stage risks: [`docs/01-philosophy-and-stages.md`](docs/01-philosophy-and-stages.md).

## 4. Capability model

Each required capability maps to specific dataset families, a verification signal, and benchmark
tiers. Nothing is trained without a way to measure it.

| Capability | Primary data families | Verification signal | Benchmark tier |
|------------|----------------------|---------------------|----------------|
| Understand large/complex repositories | Repository comprehension, architecture mapping | Evidence-cited answers; localization F1 | T2, T3 |
| Multi-file programming | Multi-file feature implementation, refactors | Build + tests + regression suite | T2, T3 |
| Software architecture | Architectural decision, trade-off analysis | Rubric + reviewer agreement | T4 |
| Dependency and interoperability analysis | Dependency/impact analysis, FFI/binding tasks | Build across the boundary; symbol-level checks | T3, T4 |
| Debugging and root-cause investigation | Fault localisation, diagnosis from artefacts | Cause identified = hidden fix accepted | T3, T5 |
| Understand before modifying | Comprehension-gated patching | Answer-before-patch gating; patch validity | T2–T5 |
| Research and documentation analysis | Docs/spec/issue analysis | Citation precision against source | T1, T5 |
| Planning and evaluating implementations | Thinker/decision tasks | Plan judged against execution outcome | T4 |
| Multi-language work | Language specialisation, cross-language change | Per-language toolchains | T1–T5 |

## 5. Data

The dataset architecture is layered: **records** (the atom) are assembled into **families**, which are
mixed into **stages** under explicit mixture ratios. Records are repository-anchored, provenance-
stamped, licence-classified, secret-scanned, deduplicated, and assigned to a split by *repository*
so that no repository appears in both training and evaluation.

Schemas and validators are executable in this repository:
[`datasets/schema/record.schema.json`](datasets/schema/record.schema.json),
[`datasets/tools/validate_dataset.py`](datasets/tools/validate_dataset.py).

Full taxonomy, construction procedures, and quality gates: [`docs/02-dataset-architecture.md`](docs/02-dataset-architecture.md).
Governance (licensing, provenance, secrets, PII, takedown): [`docs/10-data-governance.md`](docs/10-data-governance.md).

## 6. Language scope

**Primary (advanced training):** Rust, C++, C#, Python, TypeScript, Java.
**Complementary:** C, JavaScript, Go, PHP, Ruby, Lua, SQL, Bash, PowerShell.
**Additional technologies:** Assembly (x86-64, ARM64), CMake, GLSL, HLSL, WGSL.
**Frontend ecosystems:** Angular and React — trained as frameworks and development ecosystems, never
classified as programming languages.
**Explicitly out of scope for now:** Kotlin, Swift, Dart.

Per-language depth, task archetypes, and toolchain verification signals:
[`docs/03-language-specialization.md`](docs/03-language-specialization.md).

## 7. Repository-level and investigative training

Two of the three highest-value objectives. Repository-level training teaches navigation of monorepos,
deep dependency trees, mixed-language builds, legacy code, and large refactors. Investigative training
teaches a fixed eight-step discipline (observe, investigate, understand, hypothesise, compare, assess
risk, plan, validate) and the labelling of claims as fact / inference / unknown.

Detail: [`docs/04-repository-and-investigation.md`](docs/04-repository-and-investigation.md).

## 8. SFT and RL

SFT is the core stage: supervised learning on full trajectories with loss masked on environment
observations. RL is deferred until the verifier stack is trustworthy, and uses verifiable rewards
(compile, tests, regression, static analysis) rather than surface statistics such as code length or
formatting.

Detail: [`docs/05-sft-and-rl.md`](docs/05-sft-and-rl.md).

## 9. Evaluation

A dedicated benchmark, `NekoBench`, with five tiers from single-file tasks to repo-scale investigation.
Repository-level holdouts, time-sliced repositories, and canary strings protect against contamination.
Process metrics (localization accuracy, evidence citation, calibration) are reported alongside outcome
metrics (resolve rate, regression rate).

Detail: [`docs/06-evaluation.md`](docs/06-evaluation.md).

## 10. Platforms and hardware

Three environments, one strategy:

| Environment | Role | Measured constraint |
|-------------|------|---------------------|
| Local workspace (current) | Specification, data curation, validation, eval-harness development, CPU-only experiments | 4 CPU cores, 15 GB RAM, 25 GB disk, no GPU |
| Google Colab | Free/paid GPU experiments and evaluation runs | Free tier: notebook runtime ≤ 12 h, idle timeouts, fluctuating and unguaranteed availability (see [docs/07](docs/07-platforms-and-hardware.md#3-verified-platform-facts)) |
| Kaggle Notebooks | Independent GPU experiments, dataset work, comparisons | Limits are **not** documented here as fact; they are measured by our probe and recorded in the capability matrix |

No artefact may depend on a single provider. Checkpointing, resumability, and external persistence
(Hugging Face Hub / Drive) are mandatory because sessions are ephemeral.

Detail and compute budgeting: [`docs/07-platforms-and-hardware.md`](docs/07-platforms-and-hardware.md).
Probe tool: [`platforms/probe_env.py`](platforms/probe_env.py).

## 11. Roadmap

Phased delivery with explicit exit criteria and an explicit "not now" list.
[`docs/08-roadmap.md`](docs/08-roadmap.md).

## 12. Decision registry (normative)

Decisions are recorded here. Each has options, technical implications, and the evidence required to
settle it. **Nothing in the "open" state may be treated as settled in code or documentation.**

| ID | Decision | State | Options | Technical implications | Evidence required to close |
|----|----------|-------|---------|------------------------|----------------------------|
| **D1** | Base model | **Open** | (a) code-specialised open model 1–3 B; (b) 7 B class; (c) 13–34 B class; (d) train from scratch | (a,b) feasible on free-tier QLoRA; (c) requires paid/multi-session sharding; (d) infeasible without substantial compute and data | Comparative evaluation of ≥2 candidates on NekoBench T1–T2, plus measured tokens/s and VRAM on Colab and Kaggle |
| **D2** | Model size target | **Open** | small+tooling-heavy vs. larger+self-contained | Smaller models shift capability into retrieval and tool use; larger models raise every hardware cost | Same as D1; plus latency/cost per resolved task |
| **D3** | Context length | **Open** | 8k / 32k / 128k | Long context is expensive in both VRAM and time; repository scale is more reliably addressed by retrieval plus iterative navigation | Ablation: retrieval-only vs. long-context vs. hybrid on T2/T3 |
| **D4** | Trajectory representation | **Open** | (a) chat + tool calls; (b) structured plan/act/observe/evidence JSONL | (a) reuses standard chat templates and tooling; (b) makes evidence and claim-labelling first-class and machine-checkable | SFT runs comparing both on evidence-citation accuracy |
| **D5** | Loss masking policy | **Provisional** | mask observations (default) vs. train on all tokens | Masking focuses capacity on decisions; training on observations can improve world-modelling but risks memorising tool output | Ablation on T1–T2 resolve rate |
| **D6** | Tool set exposed during training | **Open** | read/grep/list/search/build/test/diff only vs. plus write/patch | Read-only tools make investigation-only data cheap to generate and safe to run at scale | Coverage analysis: which benchmark tiers are reachable with read-only tools |
| **D7** | Continued pretraining (S1) | **Open** | do / skip / defer | CPT needs raw-corpus scale and risks degrading instruction behaviour without careful mixing | S2-only baseline vs. S1→S2 ablation |
| **D8** | Preference stage (S3) | **Provisional** | DPO / ORPO / KTO / skip | Cheaper than RL and available on a single GPU; requires high-quality paired decisions | Preference win rate vs. benchmark movement correlation |
| **D9** | RL algorithm (S4) | **Open** | GRPO/RLOO (critic-free) vs. PPO | Critic-free methods fit limited VRAM but need many rollouts per prompt; rollout cost dominates | Measured rollouts/hour on both platforms; reward/benchmark correlation study |
| **D10** | Judge for non-verifiable rewards | **Open** | self-hosted open model vs. deterministic heuristics vs. human spot-checks | Proprietary judges are excluded by P7; self-hosted judging consumes the same GPU budget as training | Judge agreement with human labels (κ) ≥ target |
| **D11** | Data licensing posture | **Open** | permissive-only corpus vs. permissive + copyleft analysis-only | Restricting to permissive reduces volume; including copyleft raises output-licensing risk that must be managed, not assumed away | Licence inventory of candidate corpora + written policy decision |
| **D12** | Storage/persistence backend | **Provisional** | Hugging Face Hub (private) + Drive for checkpoints | Free tiers delete local disk between sessions, so persistence must be external and versioned | Verified restore-and-resume on both platforms |
| **D13** | Benchmark hosting | **Provisional** | this repository (public tasks) + private holdout | Public tasks enable reproduction; private holdout prevents overfitting | Contamination audit |
| **D14** | Tokenizer/language coverage | **Open** | base model tokenizer vs. extended vocabulary | Extending vocabulary improves compression for niche languages but invalidates embeddings and costs a CPT round | Tokens-per-line measurements across the six primary languages |
| **D15** | Source-control platform | **Decided** | GitHub primary; GitLab deferred | Data collection, benchmark hosting, and CI target GitHub. GitLab support stays possible but is not built, so no code may assume either provider's API | — (project decision) |
| **D16** | Training compute platforms | **Provisional** | Colab + Kaggle, complementary; free tier first, paid later | Requires a provider-independent pipeline: external checkpoint persistence, resumable runs, session-aware sizing | Capability matrix showing both platforms can complete a stage, plus measured throughput |

Chapter with reasoning: [`docs/09-open-decisions.md`](docs/09-open-decisions.md).

## 13. Non-goals for this stage

- Building the complete agent runtime, CLI, or user interface.
- Selecting a final base model without comparative evaluation (D1).
- Launching large or expensive training runs.
- Implementing product functionality unrelated to training.
- Platform integration code beyond what data collection and evaluation require. GitHub is the current
  platform (D15); GitLab is deferred and no code may depend on either provider's API shape.

## 14. Spec change control

1. Any change to a principle (P*), a stage gate, or a decision state requires an entry in the
   decision registry and a note in the chapter's *Change log* section.
2. Empirical claims must cite a source or a recorded measurement; unmeasured claims are marked
   `unverified`.
3. Version numbers are `MAJOR.MINOR`. `MAJOR` changes break downstream dataset or evaluation
   compatibility.

---

### Document map

| Chapter | Contents |
|---------|----------|
| [01](docs/01-philosophy-and-stages.md) | Training philosophy, capability model, learning stages and gates |
| [02](docs/02-dataset-architecture.md) | Record format, ten dataset families, construction, quality gates, splits |
| [03](docs/03-language-specialization.md) | Six primary languages, complementary set, toolchains, interop, frontend ecosystems |
| [04](docs/04-repository-and-investigation.md) | Repository-level task families, investigation protocol, thinker training, rubrics |
| [05](docs/05-sft-and-rl.md) | SFT data format, masking, curriculum, hyperparameters; RL rewards, hacking, rollout infra |
| [06](docs/06-evaluation.md) | NekoBench tiers, metrics, contamination control, harness, human review |
| [07](docs/07-platforms-and-hardware.md) | Local/Colab/Kaggle roles, verified limits, compute budgeting, portable experiment design |
| [08](docs/08-roadmap.md) | Phases, deliverables, exit criteria, schedule, risks |
| [09](docs/09-open-decisions.md) | Decision analysis for D1–D16 |
| [10](docs/10-data-governance.md) | Provenance, licensing, secrets, PII, dedup, dataset cards, takedown |
