# 09 — Open Decisions

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §12.

Each decision lists options, technical implications, the experiment that would settle it, and a
**tentative recommendation** that is explicitly *not* a decision. A recommendation becomes a decision
only when the required evidence exists and the registry is updated.

**Scope.** This chapter analyses D1–D16. Decisions raised by the technique review — D17 (RFT as a
stage), D18 (synthetic-data policy), D19 (distillation role), D20 (continual-learning mechanism),
D21 (RLAIF scope), D22 (verifier hardening), D23 (contrastive retrieval) — are analysed where the
technique is discussed, in [`11-training-techniques.md`](11-training-techniques.md) §2 and §3, with
their options and evidence requirements in the registry. They are not duplicated here.

---

## D1 — Base model

**Options.**

| Option | Class | Feasible on free tiers? | Strengths | Risks |
|--------|-------|--------------------------|-----------|-------|
| (a) code-specialised 1–3 B | small | Yes, comfortably | Fast iteration; many ablations per session; cheap eval | Ceiling on repo-scale reasoning; may not fit long trajectories |
| (b) 7 B class | medium | Yes with QLoRA + sharding | Best capability/compute balance today; strong code priors | ~1 run per session; slow ablation loop |
| (c) 13–34 B | large | No | Strongest reasoning | Requires paid compute; free-tier evaluation impractical |
| (d) from scratch | — | No | Full control | Infeasible: data and compute orders of magnitude short |

**Implications.** The choice drives every hardware number, the SFT hyperparameters, and whether S3/S4
are reachable at all. Choosing (a) shifts capability into retrieval and tooling (D2/D6); choosing (b)
buys reasoning at the cost of iteration speed.

**Experiment.** Evaluate ≥ 2 candidates from (a) and (b) on the P2 benchmark seed (T1 + T2), same
prompt template, 3 seeds, recording tok/s and peak VRAM per platform. Decide on resolve rate per hour
of session time, not resolve rate alone.

**Tentative recommendation.** Start with (a) to build the pipeline end-to-end, then move to (b) for
SFT v1 once the pipeline is proven. This is a sequencing recommendation, not a model commitment.

**Constraints.** Open weights, permissive licence, tool-use/chat template, tokenizer coverage of the
six primary languages (D14), and no licence that forbids commercial use if the project may need it.

---

## D2 — Model size vs. tooling

**Options.** (i) Small model + heavy retrieval/tool use; (ii) Large model + more self-contained
reasoning; (iii) Small model + a planner/executor split.

**Implications.** (i) is cheap and scales with repository size but depends on excellent retrieval and
on the model reliably deciding when to search. (ii) is expensive per token and still cannot hold a
monorepo. (iii) adds architectural complexity that this stage explicitly excludes (no runtime).

**Experiment.** Same benchmark, retrieval-only vs. no-retrieval, at two model sizes. The interaction
term decides.

---

## D3 — Context length

**Options.** 8k / 32k / 128k.

**Implications.** Attention cost and activation memory grow with sequence length; long context also
encourages "read everything" behaviour, which the investigation protocol penalises. Repository scale
exceeds any window, so retrieval is required regardless.

**Experiment.** T2/T3 with (i) retrieval-only at 8k, (ii) 32k with structural summary, (iii) 128k where
hardware permits. Compare resolve rate **and** tokens per resolved task.

**Tentative recommendation.** 8–16k with retrieval as the default; long context as a tool for dense
subsystems.

---

## D4 — Trajectory representation

**Options.** (a) chat + tool calls; (b) typed structured steps with `evidence_refs` and `claims`.

**Implications.** (a) reuses existing chat templates, tokenizers, and inference stacks; evidence lives
in prose and can only be checked by a judge. (b) makes P1 and P4 machine-checkable and enables
citation metrics as training signals, but requires a custom serialiser, a custom template, and
compatible inference code.

**Experiment.** Small SFT run under each; compare citation precision, claim-labelling accuracy, and
tool-call validity. Note that (b) makes the validator's guarantees transferable into training.

**Tentative recommendation.** (b), because the programme's differentiator is auditability, and (b) is
the only option where evidence is structural rather than stylistic.

---

## D5 — Loss masking

**Options.** Mask observation tokens (default) vs. train on all tokens.

**Implications.** Masking concentrates capacity on decisions and avoids learning to reproduce tool
output, including error text. Training on observations may improve environment modelling but wastes
most of the loss budget on text the model did not author.

**Experiment.** Two identical runs, one variable, on T1–T2.

---

## D6 — Tool set during training

**Options.** Read-only (list, read, grep, search, build, test, diff) vs. read-write (add patch/write).

**Implications.** Read-only data is safe to generate at scale, cheap to verify, and covers the whole
investigation protocol (steps 1–3 and most of 4–8 until the patch). Patch-writing data requires
sandboxed execution and careful isolation.

**Tentative recommendation.** Generate investigation data with read-only tools; use read-write only
for F5/F6 records inside containers.

---

## D7 — Continued pretraining (S1)

**Options.** Do / skip / defer.

**Implications.** CPT needs a large, clean, licensed corpus and risks degrading instruction behaviour.
The gain is uncertain when the base model is already code-specialised.

**Experiment.** S2-only vs. S1→S2, identical S2 budget. Adopt only on a clear T2+ gain.

---

## D8 — Preference stage

**Options.** DPO / ORPO / KTO / skip.

**Implications.** All are offline and single-GPU friendly. DPO needs pairs; KTO tolerates unpaired
labels; ORPO folds preference into SFT. The stage is only worth it if paired decision data is
genuinely discriminative.

**Experiment.** Preference win rate on held-out pairs, plus verifiable-tier non-regression.

---

## D9 — RL algorithm

**Options.** GRPO/RLOO (critic-free) vs. PPO.

**Implications.** Critic-free methods avoid a second model in memory but need k rollouts per prompt;
rollout cost dominates wall time, and free sessions cap prompts per session. PPO is more
sample-efficient per rollout but needs a value model.

**Experiment.** Rollouts/hour measured on both platforms; reward–benchmark correlation over ≥ 3
rounds.

---

## D10 — Judge for non-verifiable rewards

**Options.** Self-hosted open model / deterministic heuristics / human spot-checks.

**Implications.** P7 forbids proprietary judges. A self-hosted judge competes with training for the
same GPU. Heuristics are cheap but shallow. Human review does not scale to reward computation but is
required for calibration.

**Requirement.** κ ≥ 0.6 against human labels on the rubric dimensions used, and re-calibration each
round to detect drift.

---

## D11 — Data licensing posture

**Options.** (i) Permissive-only corpus; (ii) permissive + copyleft used for analysis only (no verbatim
code in outputs/datasets); (iii) unrestricted.

**Implications.** (i) is simplest and safest but shrinks the corpus, especially in C++/Java enterprise
code. (ii) increases volume and coverage but requires per-record enforcement that generated data does
not reproduce copyleft code verbatim. (iii) is not acceptable for a project that may distribute
artefacts.

**Note.** This is an engineering risk decision, not legal advice; a legal review is required before any
distribution of model weights or datasets.

**Tentative recommendation.** (ii) with mechanical enforcement: records carry `license_class`, and the
validator rejects `strong_copyleft` records with `redistribution: allowed`.

---

## D12 — Storage and persistence

**Options.** Hugging Face Hub private repos / Google Drive / Kaggle datasets / self-hosted object
storage.

**Implications.** Free-tier disks are ephemeral, so this is mandatory, not optional. Hub repos give
versioning and cheap distribution; Drive is convenient on Colab; Kaggle datasets are convenient on
Kaggle but awkward across providers.

**Requirement.** Verified restore-and-resume test on both platforms before P3.

**Tentative recommendation.** Hub as the canonical store; Drive/Kaggle as caches.

---

## D13 — Benchmark hosting

**Options.** Fully public / public subset + private holdout.

**Implications.** Public tasks enable reproduction and external critique; a private holdout prevents
overfitting and is required for honest promotion decisions.

**Tentative recommendation.** Public T1/T2 seed tasks in this repository; private holdout for T3–T5 and
for all promotion decisions.

---

## D14 — Tokenizer and language coverage

**Options.** Use the base model tokenizer as-is / extend the vocabulary.

**Implications.** Extending the vocabulary improves compression for underrepresented languages and
niche syntax (Rust macros, C++ templates, WGSL), but invalidates embedding matrices and requires a CPT
round to recover quality. Base tokenizers are often weak on Rust and shader languages.

**Experiment.** Tokens-per-line on a fixed 1 MB sample per primary language and per additional
technology. Extend only if compression gain is material and CPT is already planned (D7).

---

## D15 — Source-control platform

**State: decided.** GitHub is the current platform for data collection, benchmark hosting, and CI.
GitLab was the initial choice and is now deferred.

**Implications.**

- Repository fixtures, benchmark tasks, and collection tooling target GitHub URLs.
- No component may depend on a provider-specific API shape: collection uses plain `git` against a URL,
  so a GitLab mirror would work without code changes.
- Issue- and PR-derived data (F7, F8) is sourced from GitHub for now; the same pipeline can read GitLab
  issues later because both expose title/body/comment/label structure.
- If GitLab is re-enabled, the decision is reopened with a recorded reason rather than silently
  forking behaviour.

---

## D16 — Training compute platforms

**State: provisional.** Google Colab and Kaggle Notebooks are used together as complementary
environments, free tier first.

**Options.** (i) One platform only; (ii) both, with experiments allocated by measured capability;
(iii) paid single provider.

**Implications.**

- (i) creates a single point of failure and caps total GPU hours.
- (ii) requires the provider-independence rules R1–R8 in [`07`](07-platforms-and-hardware.md): external
  checkpoint persistence, resumable runs, session-aware sizing, one config for both.
- (iii) is deferred until the capability matrix shows free tiers cannot complete a required stage, and
  until measured throughput makes cost predictable.

**Evidence required to move past provisional.** Capability-matrix rows from both platforms showing a
stage (at minimum a smoke SFT run and an evaluation sweep) can be completed, with measured
tokens/second and observed session limits. The allocation rule is then: run each experiment on
whichever platform has capacity, and keep one comparative run per configuration on both to detect
platform-specific differences.

**Explicit non-assumption.** Neither platform guarantees a particular accelerator. Every session
probes first; the run record stores what was actually allocated.

---

## Decision hygiene

1. A decision is closed only with the evidence listed in the registry.
2. Closing a decision requires updating [`../SPECIFICATION.md`](../SPECIFICATION.md) §12, this chapter,
   and any affected code.
3. Reopening a decision is allowed and expected when new measurements contradict it; record why.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial analysis of D1–D14. |
| 0.2 | Scope note: D17–D23 are analysed in docs/11, not duplicated here. |
