<p align="center">
  <img src="assets/logo.svg" alt="Neko Code" width="160">
</p>

# Neko Code — Training Specification

**Version:** 0.1 (draft for review)
**Status:** Methodology and preparation only. No model has been selected, trained, or evaluated yet.
**Repository:** `Luna-Productions/neko-code-training` (GitHub)
**Training compute:** Google Colab + Kaggle Notebooks, complementary, free tier first (D16)
**Scope of this stage:** training philosophy, learning stages, dataset architecture, language
specialization, repository-level and investigative training, SFT and future RL methodology,
evaluation, hardware/platform strategy, roadmap, and an explicit registry of unresolved decisions.

This document is normative for the training programme. It is the entry point; each chapter in
[`public-docs/`](public-docs/) carries the depth. Where this document and a chapter disagree, this document wins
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

The organising cognitive principle is **investigate before concluding; verify before asserting** (P9,
D27). It applies to repository behaviour, causal explanations, external technical claims, and legal or
usage permissions. It does not require exposing private chain-of-thought; it requires observable
evidence, tool use, verification, and a final response that states what was checked and what remains
uncertain.

## 2. Design principles

These principles constrain every later decision. Any proposal that violates one of them must be
rejected or the principle must be formally amended (see §12).

| ID | Principle | Consequence for training |
|----|-----------|--------------------------|
| **P1** | *Evidence over recall.* Engineering claims are grounded in artefacts the model can point to. | Trajectories must contain retrievable evidence (paths, symbols, command output). Evaluation scores citation coverage, not just final answers. |
| **P2** | *Understand before modify.* Reconstruction of existing intent and contracts precedes any edit. | Tasks are structured so that the patch is the last step of a documented investigation, not the first output. |
| **P3** | *Verification ladder.* Prefer the strongest available signal. The ordered ladder is normative in the public documentation and is not restated here, so the two cannot drift. Mutation testing ranks test quality, so it vets the verifier rather than rewarding the model. | Reward and evaluation weight signals by strength; rubric-only rewards are the last resort. |
| **P4** | *Explicit uncertainty.* "Unknown" is a valid, rewarded output. | Calibration and abstention tasks are part of training and of the benchmark. |
| **P5** | *Behaviour preservation.* A change that fixes one thing and silently breaks another is a failure. | Pass-to-pass regression suites are mandatory wherever tests exist. |
| **P6** | *Repository set as the unit of learning.* The atom is `repository set + task + evidence trail`, never an isolated snippet. | Dataset records are anchored to one or more pinned repositories and split by repository set. |
| **P7** | *Sovereign toolchain.* No dependence on proprietary AI APIs or proprietary teacher models. | All data generation, judging, and reward computation uses open models, open corpora, and deterministic tooling. The private teacher policy further restricts synthetic-data generation. |
| **P8** | *Measured, not assumed.* Capabilities and limits are measured before they are relied upon. | Platform capacity, base-model choice, and reward validity each require recorded measurements. |
| **P9** | *Investigate before concluding.* A conclusion is preceded by evidence gathering, hypothesis discrimination, and verification; new evidence overrides an earlier conclusion. | Trajectories show the investigation; final answers distinguish verified, source-supported, hypothesis, unverified, and contradicted claims; no private chain-of-thought is required. |

## 3. Learning stages

Training is staged so that each stage is only attempted after its predecessor produces a measurable
capability. Stages are gated, not merely sequential.

```mermaid
flowchart LR
    S0["S0<br/>Data &amp; eval<br/>infrastructure<br/>(no GPU)"]
    S1["S1<br/>DAPT<br/>(optional)"]
    S2["S2<br/>SFT on<br/>investigative<br/>trajectories"]
    S25["S2.5<br/>RFT<br/>verifier-filtered<br/>self-samples"]
    S3["S3<br/>Preference<br/>optimisation<br/>(DPO/KTO/ORPO)"]
    S4["S4<br/>RLVR<br/>(GRPO/RLOO)"]
    S5["S5<br/>Continual,<br/>eval-driven<br/>iteration"]

    S0 -->|"harness runs<br/>end to end"| S1
    S1 -->|"ablation gain<br/>or skipped"| S2
    S2 -->|"beats base model<br/>beyond noise"| S25
    S25 -->|"pass@1 up,<br/>hidden tests agree"| S3
    S3 -->|"no verifiable<br/>regression"| S4
    S4 -->|"reward tracks<br/>benchmark"| S5
```

| Stage | Purpose | Compute class | Exit gate |
|-------|---------|---------------|-----------|
| **S0** | Dataset pipeline, schemas, validators, benchmark harness, multi-repository workspace, platform probes. | CPU only (current environment) | Schemas frozen; validators tested; ≥1 seed task per benchmark tier executes end-to-end in a sandbox. |
| **S1** | Optional continued pretraining on repository-structured code and technical prose to improve domain and long-range dependency modelling. | Single mid-range GPU, or deferred | Ablation shows a measurable gain over S2-without-S1 on Tier 2+ tasks. Skipped if the base model already scores adequately. |
| **S2** | Supervised fine-tuning on investigative trajectories: observe → investigate → understand → plan → change → verify. | Single GPU, QLoRA minimum | Benchmark resolve rate on Tier 1–2 beats base model by a margin that exceeds run-to-run noise; evidence-citation accuracy ≥ target. |
| **S2.5** | Rejection fine-tuning: sample `k` trajectories per prompt, keep only verifier-passing ones, fine-tune on survivors. Offline, no reward model, no critic. | Single GPU + sandbox | Pass@1 improves at equal inference budget; the gain survives hidden-test rotation (i.e. is not test-specific). |
| **S3** | Preference optimisation on paired engineering decisions, using verifier-derived pass/fail pairs plus human-authored design pairs. | Single GPU | Win rate on held-out decision pairs ≥ target, with no regression on verifiable tiers and no length inflation. |
| **S4** | RLVR: policy optimisation against executable verification (compile/test/regression), optimised with GRPO/RLOO. Must beat S2.5 at equal compute to justify itself. | Multi-GPU or many parallel rollouts | Reward correlates with independent benchmark score; reward-hacking probes fail to inflate reward. |
| **S5** | Continuous loop: benchmark refresh, data refresh, retrain, re-evaluate. | Mixed | Each iteration documented with a reproducible run record. |

Full detail, including inputs/outputs and per-stage risks: [`public-docs/README.md`](public-docs/README.md).

## 4. Capability model

Each required capability maps to dataset families, a verification signal, and benchmark tiers.
Nothing is trained without a way to measure it.

| Capability | Primary data | Verification signal | Benchmark tier |
|------------|--------------|---------------------|----------------|
| Understand large/complex repositories | Repository comprehension, architecture mapping | Evidence-cited answers; localisation score | T2, T3 |
| Cross-repository context intelligence | Pinned repository sets, contract mapping, dependency and API changes across repositories | Both sides pinned; contract or boundary check; build/tests on each side; regression | T4, T5 |
| Programming fundamentals and algorithms | Fundamentals, language specialisation | Compile + property/unit tests; declared operation budget where claimed | T1, T2 |
| Memory, concurrency, and resource behaviour | Fundamentals, language specialisation, debugging | Stress/leak/race checks; hidden fix | T3, T5 |
| Performance and optimisation | Fundamentals, language specialisation, debugging | Pre-registered benchmark ratio + regression | T2, T3 |
| Security and reliability | Debugging, investigation | Negative tests, static analysis, injection canary | T3, T5 |
| Software architecture | Architectural decision, trade-off analysis | Rubric + reviewer agreement | T4 |
| Dependency and interoperability analysis | Dependency/impact analysis, FFI/binding tasks | Build across the boundary; symbol-level checks | T3, T4 |
| Debugging and root-cause investigation | Fault localisation, diagnosis from artefacts | Cause identified = hidden fix accepted | T3, T5 |
| Understand before modifying | Comprehension-gated patching | Answer-before-patch gating; patch validity | T2–T5 |
| Research and documentation analysis | Documentation and specification analysis | Citation precision against source | T1, T5 |
| Planning and evaluating implementations | Decision tasks | Plan judged against execution outcome | T4 |
| Multi-language work | Language specialisation, cross-language change | Per-language toolchains | T1–T5 |
| Logical and causal reasoning | Fundamentals, architecture, debugging, investigation, technical decision | Assumption and contradiction checks; cause accuracy; conclusion revision under contradicting evidence | T3–T5 |
| External documentation and version awareness | Documentation analysis, investigation | Citation precision; version match; source-authority rubric | T1, T5 |
| Self-correction | Debugging, investigation, technical decision | Revised conclusion after a failed check or conflicting source; no regression | T3–T5 |

Multi-file editing is a workflow baseline in every programming task, not a separately scored
capability. A task may change several files without claiming a separate multi-file capability; the
capability is the cross-repository context needed to keep separate repositories consistent.

## 5. Data

The dataset architecture is layered: **records** (the atom) are assembled into **families**, which are
mixed into **stages** under explicit mixture ratios. Records are anchored to a repository set, provenance-
stamped, licence-classified, secret-scanned, deduplicated, and assigned to a split by *repository*
so that no repository appears in both training and evaluation.

Schemas and validators are executable in this repository:
[`datasets/schema/record.schema.json`](datasets/schema/record.schema.json),
[`datasets/tools/validate_dataset.py`](datasets/tools/validate_dataset.py).

Full taxonomy, construction procedures, and quality gates: [`public-docs/schemas.md`](public-docs/schemas.md).
Governance (licensing, provenance, secrets, PII, takedown): [`public-docs/schemas.md`](public-docs/schemas.md).

## 6. Language scope

**Primary (advanced training):** Rust, C++, C#, Python, TypeScript, Java.
**Complementary:** C, JavaScript, Go, PHP, Ruby, Lua, SQL, Bash, PowerShell.
**Additional technologies:** Assembly (x86-64, ARM64), CMake, GLSL, HLSL, WGSL.
**Frontend ecosystems:** Angular and React — trained as frameworks and development ecosystems, never
classified as programming languages.
**Explicitly out of scope for now:** Kotlin, Swift, Dart.

Per-language depth, task archetypes, and toolchain verification signals:
[`public-docs/README.md`](public-docs/README.md).

## 7. Repository-level and investigative training

Two of the three highest-value objectives. Repository-level training teaches navigation of monorepos,
deep dependency trees, mixed-language builds, legacy code, and large refactors. Cross-repository
training adds the harder case: several pinned repositories whose contracts, versions, and build
boundaries must be reconciled together. Investigative training teaches a fixed eight-step discipline (observe, investigate, understand, hypothesise, compare, assess
risk, plan, validate) and the labelling of claims as fact / inference / unknown.

The cognitive requirements behind that discipline are normative in
[`public-docs/README.md`](public-docs/README.md): logical consistency,
causal analysis, cross-file impact investigation, external evidence, verification, correction, and
honest uncertainty. A local error is not treated as an isolated problem until the cause and its
consequences have been checked across the repository.

Detail: [`public-docs/README.md`](public-docs/README.md).

## 8. Training methodology

The programme uses a small number of techniques in a fixed order, and deliberately rejects others.
Stages are sequenced by hard prerequisite, not preference: imitation installs the protocol, verifier-
filtered self-training consolidates it, preference optimisation removes failure modes that imitation
cannot express, and RL against the verifier is attempted only if it beats the cheaper stages at equal
compute.

### 8.1 Technique adoption status

The full analysis — mechanism, prerequisites, cost, risks, evaluation, dependencies — is in
[`public-docs/README.md`](public-docs/README.md). This table is the normative summary.

| Technique | Status | Stage | Rationale |
|-----------|--------|-------|-----------|
| PEFT / LoRA / QLoRA | **Adopted** | all | Makes every experiment affordable; no capability cost |
| SFT | **Adopted** | S2 | The only stage that installs the investigation protocol |
| Multi-task mixing | **Adopted** | S2 | One deployable model must span all families and languages |
| Curriculum ordering | **Adopted** | S2 | Free; improves stability on long trajectories |
| Synthetic data (verifier-filtered) | **Adopted, provenance-bound** | S2 | Needed for multi-file and debugging volume; subject to D18 |
| Rejection fine-tuning (RFT) | **Adopted** | S2.5 | Highest capability per GPU-hour after SFT |
| DPO / KTO | **Adopted** | S3 | Suppresses failures; cheap because pairs come from the verifier |
| ORPO | **Conditional** | S3 | Chosen over DPO when VRAM is the binding constraint |
| Continual learning (replay + battery) | **Adopted as discipline** | S5 | Prevents silent capability decay |
| Distillation | **Deferred** | P3 bootstrap or post-S4 | Compression and pipeline bootstrapping only, never capability substitution (D19) |
| DAPT / CPT | **Deferred** | S1 | Only if an ablation proves a domain gap (D7) |
| RLAIF | **Narrow scope** | S3+ | Explanation quality only, with a calibrated open judge (D21) |
| RLVR | **Deferred** | S4 | Requires a hardened verifier and measured rollout budget (D22) |
| GRPO / RLOO | **Deferred** | S4 | Machinery for RLVR; GRPO preferred over PPO on this hardware |
| PPO | **Rejected for free tiers** | — | Critic memory; GRPO dominates at equal capability |
| RLHF (human reward model) | **Not worthwhile** | — | Label cost high; a compiler is a stronger signal for code |
| Contrastive learning | **Out of scope for now** | — | Retrieval-encoder technique, not a policy objective (D23) |
| Self-distillation (logit-only) | **Not worthwhile** | — | Verifier-filtered RFT captures the gain |
| From-scratch pretraining | **Rejected** | — | Compute and data orders of magnitude short |
| Architecture research (MoE, etc.) | **Out of scope** | — | A selection criterion for D1, not a training technique |

### 8.2 Stage mechanics

SFT is supervised learning on full trajectories with loss masked on environment observations. RFT
reuses the SFT objective with verifier-filtered self-samples as data. Preference stages use DPO/KTO/ORPO
on pairs derived from verifier outcomes. RLVR optimises the same verifier the other stages filter with,
so a weak verifier becomes a direct optimiser target — which is why it is gated.

Detail: [`public-docs/README.md`](public-docs/README.md), lifecycle and paths:
[`public-docs/README.md`](public-docs/README.md), experiment protocol:
[`public-docs/testing.md`](public-docs/testing.md).

## 9. Evaluation

A dedicated benchmark, `NekoBench`, with five tiers from single-file tasks to repo-scale and
cross-repository investigation.
Repository-level holdouts, time-sliced repositories, and canary strings protect against contamination.
Process metrics (localization accuracy, evidence citation, calibration) are reported alongside outcome
metrics (resolve rate, regression rate).

Public evaluation covers the capabilities above through ordinary repository tasks. The internal
scenario catalogue, evaluation contracts, integration scenarios, expected outcomes, and thresholds are
private. Public documentation states the evaluation principles, tiers, and reported metrics, not the
internal design. No private chain-of-thought is scored.

Detail: [`public-docs/benchmarks.md`](public-docs/benchmarks.md) and
[`public-docs/benchmarks.md`](public-docs/benchmarks.md).

## 10. Platforms and hardware

Three environments, one strategy:

| Environment | Role | Measured constraint |
|-------------|------|---------------------|
| Local workspace (current) | Specification, data curation, validation, eval-harness development, CPU-only experiments | 4 CPU cores, 15 GB RAM, 25 GB disk, no GPU |
| Google Colab | Free/paid GPU experiments and evaluation runs | Free tier: notebook runtime ≤ 12 h, idle timeouts, fluctuating and unguaranteed availability (see [public-docs/testing.md](public-docs/testing.md)) |
| Kaggle Notebooks | Independent GPU experiments, dataset work, comparisons | Limits are **not** documented here as fact; they are measured by our probe and recorded in the capability matrix |

No artefact may depend on a single provider. Checkpointing, resumability, and external persistence
(Hugging Face Hub / Drive) are mandatory because sessions are ephemeral.

Detail and compute budgeting: [`public-docs/testing.md`](public-docs/testing.md).
Probe tool: [`platforms/probe_env.py`](platforms/probe_env.py).

## 11. Roadmap

Phased delivery with explicit exit criteria and an explicit "not now" list.
[`public-docs/README.md`](public-docs/README.md).

## 12. Decision registry (normative)

Decisions are recorded here. Each has options, technical implications, and the evidence required to
settle it. **Nothing in the "open" state may be treated as settled in code or documentation.**

| ID | Decision | State | Options | Technical implications | Evidence required to close |
|----|----------|-------|---------|------------------------|----------------------------|
| **D1** | Base model | **Open** | (a) code-specialised open model 1–3 B; (b) 7 B class; (c) 13–34 B class; (d) train from scratch; (e) DeepSeek-family checkpoint, size and deployment selected by L2 (D25 fixes the family) | (a,b) feasible on free-tier QLoRA; (c) requires paid/multi-session sharding; (d) infeasible without substantial compute and data; (e) requires the L2 feasibility gate | Comparative evaluation of ≥2 candidates on NekoBench T1–T2, plus measured tokens/s and VRAM on Colab and Kaggle; for (e), an L2 record covering licence, hardware, tokenizer, tool calling, PEFT, throughput, and VRAM |
| **D2** | Model size target | **Open** | small+tooling-heavy vs. larger+self-contained | Smaller models shift capability into retrieval and tool use; larger models raise every hardware cost | Same as D1; plus latency/cost per resolved task |
| **D3** | Context length | **Open** | 8k / 32k / 128k | Long context is expensive in both VRAM and time; repository scale is more reliably addressed by retrieval plus iterative navigation | Ablation: retrieval-only vs. long-context vs. hybrid on T2/T3 |
| **D4** | Trajectory representation | **Open** | (a) chat + tool calls; (b) structured plan/act/observe/evidence JSONL | (a) reuses standard chat templates and tooling; (b) makes evidence and claim-labelling first-class and machine-checkable | SFT runs comparing both on evidence-citation accuracy |
| **D5** | Loss masking policy | **Provisional** | mask observations (default) vs. train on all tokens | Masking focuses capacity on decisions; training on observations can improve world-modelling but risks memorising tool output | Ablation on T1–T2 resolve rate |
| **D6** | Tool set exposed during training | **Open** | read/grep/list/search/build/test/diff only vs. plus write/patch | Read-only tools make investigation-only data cheap to generate and safe to run at scale | Coverage analysis: which benchmark tiers are reachable with read-only tools |
| **D7** | Continued pretraining (S1) | **Open** | do / skip / defer | CPT needs raw-corpus scale and risks degrading instruction behaviour without careful mixing | S2-only baseline vs. S1→S2 ablation; the detailed experiment plan and decision rule are private |
| **D8** | Preference stage (S3) | **Provisional** | DPO / ORPO / KTO / skip | Cheaper than RL and available on a single GPU; requires high-quality paired decisions | Preference win rate vs. benchmark movement correlation |
| **D9** | RL algorithm (S4) | **Open** | GRPO/RLOO (critic-free) vs. PPO | Critic-free methods fit limited VRAM but need many rollouts per prompt; rollout cost dominates | Measured rollouts/hour on both platforms; reward/benchmark correlation study |
| **D10** | Judge for non-verifiable rewards | **Open** | self-hosted open model vs. deterministic heuristics vs. human spot-checks | Proprietary judges are excluded by P7; self-hosted judging consumes the same GPU budget as training | Judge agreement with human labels (κ) ≥ target |
| **D11** | Data licensing posture | **Open** | permissive-only corpus vs. permissive + copyleft analysis-only | Restricting to permissive reduces volume; including copyleft raises output-licensing risk that must be managed, not assumed away | Licence inventory of candidate corpora + written policy decision |
| **D12** | Storage/persistence backend | **Provisional** | Hugging Face Hub (private) + Drive for checkpoints | Free tiers delete local disk between sessions, so persistence must be external and versioned | Verified restore-and-resume on both platforms |
| **D13** | Benchmark hosting | **Provisional** | this repository (public tasks) + private holdout | Public tasks enable reproduction; private holdout prevents overfitting | Contamination audit |
| **D14** | Tokenizer/language coverage | **Open** | base model tokenizer vs. extended vocabulary | Extending vocabulary improves compression for niche languages but invalidates embeddings and costs a CPT round | Tokens-per-line measurements across the six primary languages |
| **D15** | Source-control platform | **Decided** | GitHub primary; GitLab deferred | Data collection, benchmark hosting, and CI target GitHub. GitLab support stays possible but is not built, so no code may assume either provider's API | — (project decision) |
| **D16** | Training compute platforms | **Provisional** | Colab + Kaggle, complementary; free tier first, paid later | Requires a provider-independent pipeline: external checkpoint persistence, resumable runs, session-aware sizing | Capability matrix showing both platforms can complete a stage, plus measured throughput |
| **D17** | Rejection fine-tuning as a first-class stage | **Provisional** | (a) stage S2.5 with its own gate; (b) fold into S2; (c) skip | (a) gives an attributable measurement and a mandatory baseline for S4; (b) saves a stage but makes the RFT gain invisible; (c) leaves the cheapest post-SFT gain unused | S2 vs S2→RFT delta at equal inference budget, plus hidden-test agreement |
| **D18** | Synthetic-data policy | **Open** | (a) deterministic generators only (mutation, reversion, spec→test); (b) plus open-model generation, verifier-filtered; (c) unconstrained generation | (a) is verifiable and low-risk but narrow; (b) scales but risks model collapse and requires provenance and diversity monitoring; (c) unacceptable — no verifier, no provenance | Synthetic-only vs real-only vs mixed ablation at equal tokens; diversity metrics across generations |
| **D19** | Distillation role | **Open** | (a) bootstrap only; (b) compression only; (c) both; (d) none | (a) unblocks pipeline work on small sessions; (b) needs a checkpoint worth compressing; (d) forgoes a cheap deployment win | Student-vs-teacher gap at ≤ ¼ parameters; licence review of teacher outputs |
| **D20** | Continual-learning mechanism | **Open** | (a) replay buffer + full retrain; (b) adapter lineage per generation; (c) regularisation (EWC-style) | (a) is simplest and most predictable but costs 10–20 % extra tokens per round; (b) isolates generations but complicates merging and evaluation; (c) is unproven at this scale | Forgetting matrix across two generations; battery pass rate |
| **D21** | RLAIF scope | **Provisional** | (a) explanation and design dimensions only; (b) also correctness; (c) none | (a) uses a judge where no verifier exists, capped at 5 % reward weight; (b) puts a noisy learned signal on the dimension a compiler already measures; (c) forgoes explanation quality | Judge agreement with human labels (κ ≥ 0.6) before use; no regression on verifiable tiers |
| **D22** | Verifier hardening standard | **Provisional** | (a) test-integrity diff + fail-to-pass + hidden rotation + mutation floor; (b) subset; (c) none | (a) is the minimum for RLVR and RFT filtering to be trustworthy; (b) leaves specific gaming routes open; (c) makes S2.5/S4 reward-driven overfitting certain | Hacking-probe suite passes; reward–benchmark correlation study |
| **D23** | Contrastive retrieval training | **Deferred** | (a) in scope once retrieval is the measured bottleneck; (b) out of scope | (a) an encoder is 10²–10³× cheaper than policy training and improves navigation inputs; (b) avoids a second model in the stack | Recall@k on navigation tasks, and end-to-end effect on T2/T3 resolve rate |
| **D24** | Specialisation priority | **Decided** | Luna 1 is the first and only active specialisation; Venus is postponed; frontend and design work is reserved for Venus | No parallel Luna/Venus tracks; current dataset, benchmark, and training work targets Luna 1 | Owner direction, 2026-12-01 |
| **D25** | Base-model family | **Decided (family only)** | DeepSeek is the intended base-model family for Luna 1; the exact checkpoint, deployment, and local-versus-hosted choice remain D1 | The family constraint narrows D1; it does not select a checkpoint or relax P7 | Owner direction, 2026-12-01; D1 evidence still required |
| **D26** | AI teacher policy | **Decided; details private** | No proprietary teacher models or proprietary AI APIs; no external agent as a repository operator or training-workflow participant; every synthetic record carries provenance and a usage permission | Teacher identity, version, configuration, prompts, and deployment are private; teacher outputs are independently validated | Owner direction; the public validator and tests enforce provenance and permission rules |
| **D27** | Cognitive direction | **Decided** | Luna 1 is developed as a logic-oriented, investigative model: investigate before concluding, verify before asserting; it must not copy a teacher's response style or private reasoning | Observable investigation and evidence are required; private chain-of-thought is neither collected nor scored; external tooling is a separate implementation dependency | Owner direction; [`public-docs/README.md`](public-docs/README.md) states the public principles; the detailed architecture and evaluation suite are private |
| **D28** | Teacher deployment and P7 compliance | **Open; details private** | Local open-weight inference, a hosted service under a formal P7 amendment, or no teacher-generated data until resolved | The detailed deployment analysis, hardware estimate, and provider terms are private | A formal P7 decision plus a measured feasibility record covering licence, hardware, throughput, and cost |
| **D29** | Luna-1 Pretrain v1 | **Decided (scope only); details private** | The first official pretraining system targets logic, mathematics, and back-end languages; checkpoint, corpus, tokenizer, compute, and start date remain open under D1, D7, D11, D14, and the private launch gates | v1 is defined as continued pretraining on the D1 checkpoint; synthetic teacher data is disabled; `training_started` is false and every blocking gate is open | Owner direction, 2026-12-01; private plan and readiness validator must pass before any run; no run has started |

Chapters with public reasoning: [`public-docs/README.md`](public-docs/README.md) for the decision
status index, [`public-docs/README.md`](public-docs/README.md) for the public
direction summary, [`public-docs/README.md`](public-docs/README.md) for the public teacher and
provenance rules, and [`public-docs/README.md`](public-docs/README.md) for the
public cognitive principles. Detailed D24–D29 analysis is private.

## 13. Non-goals for this stage

- Building the complete agent runtime, CLI, or user interface.
- Selecting a final base model without comparative evaluation (D1).
- Launching large or expensive training runs.
- Using an external OpenAI-based agent as a teacher, judge, reward model, or repository operator (D26).
- Introducing another AI teacher without explicit owner approval and a formal P7 review.
- Using OpenAI model outputs as training examples, trajectories, preference labels, reward signals, evaluation labels, or dataset-filtering decisions.
- Treating the selected teacher as the student's base checkpoint or architecture; teacher selection does not settle D1 or D2.
- Collecting or exposing private chain-of-thought as a training or evaluation requirement (D27).
- Claiming that live web search, browsing, or a model-facing repository tool loop exists when only the requirement is documented (D27).
- Implementing product functionality unrelated to training.
- Storing official model checkpoints, weights, adapters, tokenizer payloads, model cards, or release artifacts in this repository; those belong to the private `Luna-Productions/luna-1` repository ([`public-docs/repository-boundary.md`](public-docs/repository-boundary.md)).
- Publishing Luna 1 or any of its protected assets as an open-source model. Luna 1 is Category C proprietary and has no public release path ([`public-docs/distribution-policy.md`](public-docs/distribution-policy.md)).
- Platform integration code beyond what data collection and evaluation require. GitHub is the current
  platform (D15); GitLab is deferred and no code may depend on either provider's API shape.

## 14. Spec change control

1. Any change to a principle (P*), a stage gate, or a decision state requires an entry in the
   decision registry and a note in the chapter's *Change log* section.
2. Empirical claims must cite a source or a recorded measurement; unmeasured claims are marked
   `unverified`.
3. Version numbers are `MAJOR.MINOR`. `MAJOR` changes break downstream dataset or evaluation
   compatibility.
4. A distribution or intellectual-property change requires an explicit owner decision recorded in
   [`public-docs/distribution-policy.md`](public-docs/distribution-policy.md) and the private Luna 1 annex. It does not change
   a P*, stage gate, or decision state unless that change is separately recorded under rule 1.

---

### Document map

| Document | Contents |
|---------|----------|
| [`public-docs/README.md`](public-docs/README.md) | Public documentation index and confidentiality boundary |
| [`public-docs/benchmarks.md`](public-docs/benchmarks.md) | Public benchmark tiers, metrics, task rules, and commands |
| [`public-docs/schemas.md`](public-docs/schemas.md) | Public dataset, task, and run-record schemas |
| [`public-docs/testing.md`](public-docs/testing.md) | Tests, validators, CI, sandbox, and platform checks |
| [`public-docs/architecture.md`](public-docs/architecture.md) | Public repository layout and interfaces |
| [`public-docs/repository-boundary.md`](public-docs/repository-boundary.md) | Public/private responsibility split |
| [`public-docs/distribution-policy.md`](public-docs/distribution-policy.md) | Distribution categories and Luna 1 proprietary status |
| [`public-docs/contributing.md`](public-docs/contributing.md) | Contribution and review rules |
