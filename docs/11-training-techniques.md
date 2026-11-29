# 11 — Training Technique Catalogue

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §8.
Lifecycle and ordering: [`12-training-lifecycle.md`](12-training-lifecycle.md).
Experiment protocol: [`13-experimental-standards.md`](13-experimental-standards.md).

This chapter answers one question per technique: **should Neko Code use it, and if so, when?**
It deliberately separates things that are commonly listed together but belong to different categories.

## 1. Five axes, not one list

The techniques in the brief are not interchangeable. They differ in *what is being optimised*, *how the
optimiser works*, *what is being saved*, *what data is used*, and *what model is assumed*.

| Axis | Question it answers | Techniques on this axis |
|------|--------------------|--------------------------|
| **A. Training objective** | What loss is minimised? | CPT/DAPT (causal LM), SFT (causal LM, masked), DPO, ORPO, KTO (preference), PPO/GRPO/RLOO (policy gradient), KD (divergence), contrastive (InfoNCE) |
| **B. Optimisation algorithm** | How are parameters updated? | AdamW + SGD variants; PPO's clipped surrogate; GRPO/RLOO's group-relative advantages; DPO's closed-form classifier loss; ORPO's odds-ratio term |
| **C. Efficiency technique** | How is the update made affordable? | LoRA, QLoRA, DoRA, adapters, gradient checkpointing, packing, 4-bit optimisers, ZeRO/FSDP, vLLM rollouts |
| **D. Data strategy** | Where do the training examples come from? | curation, dedup, synthetic generation, rejection sampling, curriculum ordering, multi-task mixing, self-distillation, replay |
| **E. Model architecture** | What is the model itself? | dense vs. MoE, attention variant, context window, tool interface |

Consequences of the separation:

- **LoRA is not a training method.** It is a parameterisation of the update. "SFT with QLoRA" and
  "DPO with LoRA" are different objectives sharing the same efficiency technique.
- **RLVR is not an algorithm.** It names a *reward source* (an executable verifier). It can be optimised
  by GRPO, RLOO, or PPO; it can also be approximated offline by rejection fine-tuning.
- **RFT is SFT with a data strategy.** Nothing changes in the objective; rejection sampling changes the
  data distribution.
- **RLHF and RLAIF are the same objective with different label provenance** (human vs. model
  preference). Neither is inherently "better"; both inherit the reliability of their labels.
- **CPT, DAPT and SFT are the same objective** (next-token prediction) at different data regimes and
  supervision densities. Treating them as three separate "methods" obscures that the only real
  difference is the corpus and the masking.

Axis E is recorded here only to keep it out of the training discussion: Neko Code fine-tunes existing
open models. Architecture choice is a **base-model selection criterion** (D1), not a training technique.

### 1.1 Classification of every technique in the brief

| Technique | A. Objective | B. Algorithm | C. Efficiency | D. Data | Primary role |
|-----------|--------------|--------------|---------------|---------|--------------|
| Continued pretraining (CPT) | Causal LM | AdamW | LoRA/QLoRA, FSDP | Raw domain corpus | Domain adaptation |
| Domain-adaptive pretraining (DAPT) | Causal LM | AdamW | LoRA/QLoRA | Filtered domain corpus | Domain adaptation |
| Supervised fine-tuning (SFT) | Causal LM (masked) | AdamW | LoRA/QLoRA | Curated trajectories | Behaviour cloning |
| PEFT (umbrella) | — | — | LoRA/DoRA/adapters | — | Efficiency |
| LoRA / QLoRA | — | — | Low-rank + quantised base | — | Efficiency |
| Rejection fine-tuning (RFT) | Causal LM (masked) | AdamW | LoRA/QLoRA | Verifier-filtered self-samples | Self-improvement (offline) |
| DPO | Preference (pairwise) | Closed-form classifier loss | LoRA + frozen reference | Chosen/rejected pairs | Preference shaping |
| ORPO | Preference + SFT | Odds-ratio penalty | No reference model | Chosen/rejected pairs | Single-stage preference |
| KTO | Preference (binary) | Utility-based loss | LoRA + reference | Desirable/undesirable labels | Preference from binary signals |
| RLHF | Preference → policy | PPO (typically) | Reward model + policy | Human comparisons | Alignment |
| RLAIF | Preference → policy | PPO/DPO | Reward model or judge | Model-generated labels | Alignment at scale |
| RLVR | Verifiable reward → policy | GRPO/RLOO/PPO | Rollout sandbox | Executable checks | Correctness optimisation |
| PPO | Policy gradient | Clipped surrogate + critic | Value model in memory | Rollouts + rewards | General RL |
| GRPO | Policy gradient | Group-relative advantage | No critic | Rollouts + rewards | Memory-efficient RL |
| Knowledge distillation | Divergence / SFT | AdamW | Student size | Teacher outputs | Compression, bootstrapping |
| Self-distillation | Divergence / SFT | AdamW | — | Own outputs | Iterative self-improvement |
| Curriculum learning | (ordering) | — | — | Difficulty-sorted data | Sample efficiency |
| Multi-task learning | Causal LM (mixture) | AdamW | — | Mixed families | One model, many tasks |
| Contrastive learning | InfoNCE | AdamW | Bi-encoder | (query, positive, negative) | Retrieval quality |
| Continual learning | Any | Any + replay/regularisation | Adapters, replay buffer | Sequential corpora | Avoiding forgetting |
| Synthetic data | (data source) | — | — | Generated tasks/trajectories | Scale |

## 2. Technique cards

Each card is a decision aid, not a tutorial. **Status** refers to the adoption triage in §4.

Techniques that differ in only one dimension are documented together — ORPO with KTO (both preference
objectives over the same pair data), RLHF with RLAIF (same objective, different label provenance), PPO
with GRPO/RLOO (same policy-gradient family, different variance reduction), distillation with
self-distillation (same divergence objective, different teacher). Every one of the 21 techniques in the
brief still appears individually in the classification table in §1.1, so nothing is lost by grouping.

---

### 2.1 Continued pretraining (CPT) — *postpone*

**What it does.** Continues next-token training on a large unlabelled corpus after the base model's
original pretraining, so the model's distribution shifts toward the domain (code, build files, docs).

**Capability it could improve.** Long-range dependency modelling inside repositories, familiarity with
build-system and configuration idioms, lower perplexity on technical prose — indirectly, better
navigation and fewer hallucinated APIs.

**Prerequisites.** 1–10 B+ tokens of clean, licence-classified, decontaminated text; a tokenizer
decision (D14); a compute budget measured in GPU-days; a replay slice of general data to limit drift.

**Cost.** The highest of any stage here: roughly `6 × N_params × tokens` FLOPs, plus checkpoint storage.
On a 16 GB accelerator a 7 B model at 4-bit can *run*, but a useful CPT budget does not fit a free-tier
session; it must be sharded across many sessions.

**Advantages.** Attacks the root cause (domain mismatch) rather than the symptom (task format). Gains
transfer to every downstream task, including ones not in the SFT mixture.

**Limitations and risks.** Instruction-following degrades without careful mixing; licence exposure is
largest at this scale; gains are often smaller than expected when the base model is already
code-specialised; results are noisy and expensive to ablate.

**Evaluation.** Held-out perplexity on a repository-structured corpus (necessary but insufficient);
downstream S2 delta on T2/T3 (decisive); general-instruction regression slice; contamination audit.

**Depends on / complements.** Depends on D1 (base model) and D14 (tokenizer). Competes with S2 for the
same budget. Must precede SFT if used at all, because CPT after SFT destroys the behaviour.

---

### 2.2 Domain-adaptive pretraining (DAPT) — *postpone, preferred over CPT if needed*

**What it does.** CPT restricted to a filtered in-domain corpus, typically with a smaller budget and an
explicit in-domain/out-domain mixing ratio. For Neko Code the "domain" is repository structure: file
contents prefixed by their import/include neighbourhood and build manifest.

**Capability it could improve.** The same as CPT, with better return per GPU-hour because the corpus is
narrower and cleaner.

**Prerequisites.** A repository-structured corpus (not raw GitHub dumps): file-level documents with
import graphs, build files, tests, and docs; dedup; near-duplicate fork removal; benchmark
decontamination.

**Cost.** 10–30 % of a full CPT budget, but still multi-session.

**Advantages.** Targets the actual gap. The structured prefix teaches the model that code lives in a
graph, which is the repository-level skill this programme is about.

**Limitations and risks.** Narrow corpora overfit faster; the mixing ratio is a sensitive
hyperparameter; measured gains can vanish after SFT if the SFT mixture is already domain-heavy.

**Evaluation.** Same as CPT, plus an ablation against SFT-only at equal total compute (not equal
tokens) — that is the only fair comparison.

**Depends on / complements.** Optional pre-stage to S2; blocked by D7.

---

### 2.3 Supervised fine-tuning (SFT) — *adopt (core)*

**What it does.** Minimises negative log-likelihood of the *decision tokens* in curated trajectories
(see [`05`](05-sft-and-rl.md) §A1). Behaviour cloning of the investigation protocol.

**Capability it could improve.** All of them, because it is the only stage that teaches the protocol
shape: investigate → understand → plan → change → verify, with evidence and claim labels.

**Prerequisites.** The ten dataset families with provenance, gates G1–G10, and a repository-level split;
a rendering template (D4); a masking policy (D5).

**Cost.** Moderate: 1–3 B models fit a free-tier session; 7 B needs QLoRA and sharding.

**Advantages.** Sample-efficient relative to RL, stable, debuggable (you can read the data), and the
only stage where you control exactly which behaviour is demonstrated.

**Limitations and risks.** Ceiling is the data: it cannot exceed the quality of the trajectories, and it
learns to imitate failures if they are in the corpus. It also cannot express "this output is wrong but
that one is right" — that needs preference or RL.

**Evaluation.** Resolve rate on T1–T2 versus base, with the gain exceeding the noise band; evidence
citation accuracy; per-family validation loss; general-instruction regression.

**Depends on / complements.** Requires S0/S1 output. Feeds RFT (§2.6), preference stages (§2.8–2.10),
and RLVR (§2.11).

---

### 2.4 Parameter-efficient fine-tuning (PEFT) — *adopt*

**What it does.** Trains a small number of added parameters instead of the full model. LoRA adds a
low-rank update `ΔW = BA` with `B ∈ R^{d×r}`, `A ∈ R^{r×k}`, scaled by `α/r`; QLoRA additionally stores
the frozen base in 4-bit NF4 with double quantisation and paged optimisers; DoRA decomposes the update
into magnitude and direction.

**Capability it could improve.** None directly — it makes every other stage affordable, and it makes
ablation grids possible (swap adapters instead of retraining).

**Prerequisites.** A base model with a compatible architecture; target-module selection (attention
projections are the usual default; MLP modules matter more for knowledge-heavy adaptation).

**Cost.** QLoRA on a 7 B model at 2 k tokens ≈ 6–10 GB VRAM (estimate; measure per platform, see
[`07`](07-platforms-and-hardware.md) §5).

**Advantages.** 10–100× less optimiser state; multiple adapters per base model; the frozen base can
serve as the DPO reference at zero extra memory.

**Limitations and risks.** Low rank caps how much new behaviour can be learned — a rank chosen for SFT
may be too small for DAPT. Adapters are easy to overfit. Merging quantised adapters into a quantised
base loses precision. Multiple adapters cannot be composed naively without interference.

**Evaluation.** Same task metrics as the full-FT equivalent, plus a parity check: LoRA vs. full FT on a
small model at equal *compute* to confirm the adapter is not the bottleneck.

**Depends on / complements.** Used by S1, S2, S2.5, S3, S4. Enables the multi-adapter experiments that
make D5/D8/D9 answerable.

---

### 2.5 Synthetic data — *adopt with hard provenance rules*

**What it does.** Generates training material instead of collecting it: mutation-based bug injection,
spec → test → implementation, doc → task, commit reversion, cross-language translation pairs, and
trajectory sampling from open models.

**Capability it could improve.** F5/F6 volume (bug-fix and diagnosis tasks are scarce in the wild at the
right difficulty), multi-language coverage, and long-tail cases that no human curated.

**Prerequisites.** A generator (open model or deterministic tooling only — P7); a verifier to filter;
dedup across generated and human data; provenance fields (`generator.kind`, `name`, `version`);
licence review of generated content; contamination checks against the benchmark.

**Cost.** Generation is cheaper than training but not free: sampling dominates, and every candidate must
be executed to be trusted. Budget it as rollout cost (§2.11).

**Advantages.** Scales difficulty on demand; deterministic generators (mutation, reversion) produce
verifiable tasks with known answers.

**Limitations and risks.** **Model collapse**: training repeatedly on your own outputs narrows the
distribution and amplifies errors. Diversity loss, benchmark leakage through generation prompts, and
subtle unverifiable errors in rubric-scored synthetic tasks. A generator that writes the task and the
answer can encode the same mistake in both.

**Evaluation.** Compare synthetic-only vs. real-only vs. mixed on the same benchmark, at equal token
budget. Track output diversity (distinct n-grams, AST-shape entropy) across generations. Audit a random
sample by hand each round.

**Depends on / complements.** Feeds S2 and S2.5; depends on the verifier; interacts badly with
continual learning if replay is not maintained.

---

### 2.6 Rejection fine-tuning (RFT) — *adopt early (S2.5)*

**What it does.** Samples `k` trajectories per prompt with the current model, executes them, keeps only
those that pass verification, and fine-tunes on the survivors. Also called expert iteration / STaR-style
self-training. The objective is unchanged SFT; the *data distribution* is now the model's own successes.

**Capability it could improve.** Pass@1 on anything the verifier can check: compile-fix, test-fix,
multi-file edits. It is the cheapest way to convert "the model can sometimes do this" into "the model
usually does this".

**Prerequisites.** A working verifier and sandbox (the same one S4 needs); sampling throughput;
deduplication of near-identical successful trajectories; hidden-test discipline so that success is not
test-specific.

**Cost.** `k` samples per prompt is the dominant cost — roughly `k ×` inference. No critic, no reward
model, no PPO. Typically one order of magnitude cheaper than RLVR for most of the gain.

**Advantages.** Offline and stable; reuses the SFT pipeline; needs no reward model; naturally filters
out the failure modes the model already avoids; the retained data is inspectable.

**Limitations and risks.** Learns only from successes, so it cannot directly suppress a specific
failure mode (preference data can). Diversity collapses if `k` is small and filtering is aggressive.
Self-reinforcement of shortcuts is possible when tests are visible. Gains saturate once the model
already solves the prompt — pass@k stops improving before pass@1 does, which is the diagnostic.

**Evaluation.** Pass@1 up **while pass@k stays flat** indicates selection and consolidation rather than
new capability — expected and acceptable for RFT, but it means the next gain must come from new data or
RL. Always re-run the hidden-test rotation and the regression battery.

**Depends on / complements.** Requires S2. Feeds S3 (its failures are excellent rejected samples) and
S4 (it is the offline baseline RLVR must beat).

---

### 2.7 Curriculum learning — *adopt as data ordering*

**What it does.** Orders training examples by difficulty (or by prerequisite structure) instead of
shuffling uniformly.

**Capability it could improve.** Sample efficiency and stability on long-horizon tasks: learning the
protocol on short single-file tasks before repo-scale ones.

**Prerequisites.** A difficulty label per record (already required: `difficulty` 1–5) and a way to keep
the hard tail in the mixture so the model does not forget it.

**Cost.** Zero compute; a scheduling decision.

**Advantages.** Cheaper than more data; reduces early-training noise; makes long trajectories learnable
before they dominate the loss.

**Limitations and risks.** Evidence in the literature is mixed and task-dependent. A pure easy→hard
schedule can cause forgetting of easy tasks and can bias the model toward short answers. It interacts
with packing: if records are packed, ordering is only approximate.

**Evaluation.** Curriculum vs. uniform shuffle at equal steps, same seed set. Report per-difficulty
slices, not just the mean.

**Depends on / complements.** A property of S2/S2.5 scheduling; no separate stage.

---

### 2.8 Multi-task learning — *adopt (structural requirement)*

**What it does.** Trains one model on several families/languages simultaneously with a mixture policy.

**Capability it could improve.** Cross-language transfer, and the ability to switch between investigation
and implementation without a mode flag — which is what repository work demands.

**Prerequisites.** Per-family validation splits (so interference is visible), mixture weights
(`02` §3.2), and enough capacity: interference is a capacity symptom, not a bug.

**Cost.** None beyond SFT; but it constrains batch composition (no batch may be single-family).

**Advantages.** Positive transfer between related languages and task shapes; one deployable model
instead of a routing system.

**Limitations and risks.** Negative transfer — improving F6 at the cost of F3 — is common and silent
unless per-family metrics are tracked. Rare languages get starved by frequent ones.

**Evaluation.** Per-family deltas against single-family baselines; a "no family regressed by more than
ε" rule; interference heat-map across families.

**Depends on / complements.** Governs the S2/S2.5 mixture; interacts with curriculum (order within the
mixture) and with continual learning (replay keeps old families alive).

---

### 2.9 DPO — *adopt (S3)*

**What it does.** Optimises a closed-form preference objective on `(prompt, chosen, rejected)` triples
without a reward model or rollouts in the loop:
`−log σ(β·[log π(y_w)/π_ref(y_w) − log π(y_l)/π_ref(y_l)])`.

**Capability it could improve.** Decision quality where verification is weak or ambiguous: choosing
between two defensible fixes, refusing to invent an API, preferring the smaller diff, abstaining when
evidence is insufficient.

**Prerequisites.** Genuinely discriminative pairs. For Neko Code these come cheaply from the verifier:
same prompt, one trajectory that passes and one that fails, plus human-authored pairs for F3/F9. A
reference model (the frozen base under a LoRA adapter costs no extra memory).

**Cost.** One forward pass per pair per step; no rollouts. Single-GPU friendly.

**Advantages.** Turns binary pass/fail signals into a comparative objective; suppresses failure modes
that SFT and RFT cannot (RFT only shows successes). Cheaper than RL by orders of magnitude.

**Limitations and risks.** The implicit reward can be gamed (verbosity, formatting); length bias is
well documented; distribution shift as the policy moves away from the pair distribution; poor pairs
teach nothing but still consume capacity; over-optimisation degrades diversity.

**Evaluation.** Win rate on held-out pairs judged by an independent verifier or human; **no regression**
on T1–T3; mean output length must not increase materially (verbosity guard); KL to reference tracked.

**Depends on / complements.** Requires S2/S2.5. Alternative to RLVR when the verifier cannot score
quality, only correctness.

---

### 2.10 ORPO and KTO — *evaluate as DPO alternatives*

**ORPO** folds preference learning into SFT with an odds-ratio penalty and **no reference model**:
`L = L_SFT + λ·L_OR`. Saves the reference model's memory and one pipeline stage.

**KTO** needs only binary `desirable` / `undesirable` labels per example, no pairing, and uses a
reference point with asymmetric utility. This matches verifier output exactly: pass = desirable, fail =
undesirable.

**Capability it could improve.** Same as DPO. KTO's practical advantage for Neko Code is that failed
trajectories are abundant and do not need to be paired with a success on the same prompt.

**Prerequisites.** ORPO: pairs (same as DPO) plus an SFT-quality dataset. KTO: a balanced set of binary
labels; imbalance skews the loss.

**Cost.** ORPO: one model in memory (cheapest of the three). KTO: reference model, but no pairing
constraint.

**Advantages.** ORPO is the best fit when VRAM is the binding constraint. KTO is the best fit when
labels are binary and pairing is expensive.

**Limitations and risks.** ORPO couples preference and imitation, so a bad SFT set corrupts both. KTO is
sensitive to label noise and to the desirable/undesirable ratio; it also has less tooling maturity.

**Evaluation.** Same protocol as DPO, plus a head-to-head on the same pairs at equal compute. Choose on
measured win rate, not on popularity.

**Depends on / complements.** Direct substitutes for DPO in S3; mutually exclusive per run, comparable
across runs.

---

### 2.11 RLHF and RLAIF — *narrow scope / mostly not worthwhile*

**What they do.** RLHF trains a reward model on human comparisons, then optimises the policy against it
(usually PPO). RLAIF replaces human labels with model judgements.

**Capability they could improve.** Alignment-style qualities: tone, helpfulness, explanation quality —
dimensions where no executable check exists.

**Prerequisites.** RLHF: thousands of high-quality human comparisons, a reward model, and PPO
infrastructure. RLAIF: a calibrated open judge (κ ≥ 0.6 against human labels, D10), plus the same PPO
infrastructure.

**Cost.** High. Human labelling is the bottleneck; the reward model doubles memory; PPO adds a critic.

**Advantages.** The only mechanism that optimises subjective quality at scale. Useful for the
*explanation* half of Neko Code's output.

**Limitations and risks.** For code, correctness dominates quality and the verifier already measures it;
a learned reward model is a weaker signal than a compiler. Reward-model over-optimisation (Goodhart) is
severe. Proprietary judges are excluded by P7, so RLAIF consumes the same GPU budget as training and
inherits the judge's biases and self-preference.

**Evaluation.** Judge agreement with human labels before use; win rate on held-out human-scored samples;
**no change** on verifiable tiers (a quality gain that costs correctness is a failure).

**Depends on / complements.** Only after S3; scoped to the 5 % rubric weight in the reward vector
(`05` §B2). Never used for correctness.

---

### 2.12 RLVR (reinforcement learning with verifiable rewards) — *postpone to S4*

**What it does.** Optimises the policy against rewards computed by executing the model's output:
compilation, unit tests, integration tests, static analysis, regression suites, reproducible execution.
The reward is programmatic, not learned. The optimiser is usually GRPO or RLOO.

**Capability it could improve.** Pass@1 on tasks with executable acceptance — which is most of Neko
Code's target work. It is the only technique that can learn from *failure* directly at scale.

**Prerequisites.** Everything S4 requires: reliable sandbox, hidden tests, regression suites, mutation
testing, reward-hacking probes, measured rollout throughput, and a reward–benchmark correlation study.

**Cost.** Dominated by rollouts: `k` attempts × tasks × prompt iterations, each with container startup
and a full build. Typically the most expensive stage in the programme.

**Advantages.** Directly optimises the thing we care about (does it work); no teacher, no human labels;
scales with compute rather than with annotation.

**Limitations and risks.** Specification gaming is the central risk: deleting tests, special-casing
inputs, hardcoding expected values, exploiting flaky tests. Sparse terminal reward makes credit
assignment hard on long trajectories. Verifier coverage gaps mean the model is optimised on what is
checked, not what matters.

**Evaluation.** Reward and independent benchmark score must move together; hacking probes must fail to
gain reward; hidden-test rotation; pass@1 up without a matching drop on unseen repositories.

**Depends on / complements.** Requires S2/S2.5 (format and competence), benefits from S3 (decision
quality), and must beat RFT at equal compute to justify itself.

**Verifier design** — the part that decides whether this stage helps or harms — is in §3.

---

### 2.13 PPO and GRPO/RLOO — *GRPO preferred; PPO not for free tiers*

**PPO** maximises a clipped surrogate objective with a learned value function (critic) and a KL penalty
to a reference policy. Stable and general, but the critic is a second model of comparable size.

**GRPO** drops the critic: for each prompt it samples a group of `G` outputs, uses the group mean and
standard deviation as the baseline, and applies a PPO-style clipped update. Memory scales with the
policy only; compute scales with `G`.

**RLOO** uses a leave-one-out baseline over the group — similar trade-off, slightly different variance.

**Capability they could improve.** They are the machinery behind RLVR; the capability gain comes from
the reward, not the algorithm.

**Prerequisites.** GRPO/RLOO: `G ≥ 4` rollouts per prompt and a stable reward scale. PPO: a critic, more
memory, and careful value-loss tuning.

**Cost.** GRPO: `G ×` inference plus one backward pass per group. PPO: the same plus critic training.

**Advantages.** GRPO fits single-GPU budgets and removes a whole class of value-function bugs.

**Limitations and risks.** Group-relative advantages are noisy when rewards are nearly uniform (all-pass
or all-fail prompts carry no signal) — filter those prompts out rather than wasting rollouts. PPO's
critic can be poorly calibrated on sparse rewards.

**Evaluation.** Rollouts/hour measured per platform; reward variance within groups (should be non-zero);
KL to reference; benchmark movement.

**Depends on / complements.** S4 implementation detail; decision D9.

---

### 2.14 Knowledge distillation and self-distillation — *postpone (bootstrap or compression only)*

**What it does.** Transfers behaviour from a teacher to a student. Token-level: minimise
`KL(p_teacher ‖ p_student)` on the same prefix. Sequence-level: SFT on teacher samples. On-policy
variants (GKD) let the student generate and the teacher score.

**Capability it could improve.** (a) *Bootstrapping*: a 1–3 B student that imitates a larger open model
so the whole pipeline can be exercised on free tiers. (b) *Compression*: a smaller deployable model
distilled from a strong Neko Code checkpoint.

**Prerequisites.** An open teacher (P7 forbids proprietary ones); teacher inference budget; licence
review of teacher outputs; for compression, a strong checkpoint to distil from.

**Cost.** Teacher inference over the corpus, plus student training. Cheaper than training the teacher.

**Advantages.** The only way to get a small model with large-model behaviour; useful for producing a
fast, cheap evaluation proxy.

**Limitations and risks.** The student inherits the teacher's errors and cannot exceed it; distillation
compresses behaviour but does not add capability; a teacher with a different tokenizer complicates
token-level distillation (sequence-level is tokenizer-agnostic).

**Evaluation.** Student vs. teacher on T1–T2 at ≤ ¼ the parameters; agreement rate on held-out
trajectories; regression battery.

**Depends on / complements.** Bootstrapping variant can run early (after P2) to unblock pipeline work;
compression variant runs after S2/S4 when there is something worth compressing.

---

### 2.15 Contrastive learning — *defer (retrieval component only)*

**What it does.** Trains an encoder with InfoNCE so that related pairs (query, relevant code) are close
and unrelated pairs are far, typically with in-batch negatives.

**Capability it could improve.** Repository retrieval quality: which files to read first, which symbols
match a description. That feeds navigation, which is a core Neko Code capability.

**Prerequisites.** A bi-encoder, labelled or synthetically derived (query, positive) pairs, and hard
negatives.

**Cost.** Small relative to LLM training — an encoder is 10²–10³× cheaper.

**Advantages.** Cheap, fast at inference, and orthogonal to the policy: it improves the *inputs* to
reasoning rather than the reasoning itself.

**Limitations and risks.** It optimises similarity, not correctness; a better retriever can still be fed
to a model that reasons badly. Adding a second model to the stack is a maintenance cost.

**Evaluation.** Recall@k and nDCG on a repository-navigation task; end-to-end effect on T2/T3 resolve
rate (the only metric that matters).

**Depends on / complements.** Only relevant once retrieval is measured as the bottleneck (D3 ablation).
Out of scope before that.

---

### 2.16 Continual learning — *adopt as S5 discipline*

**What it does.** Keeps updating the model over time without losing earlier capabilities, via replay
buffers, regularisation (EWC-style), or adapter isolation per generation.

**Capability it could improve.** Preserves every capability while the benchmark, libraries, and
languages evolve.

**Prerequisites.** A fixed regression battery; a replay slice of earlier data with its manifests; a
versioned checkpoint lineage; the ability to roll back.

**Cost.** Replay inflates each round's token budget by 10–20 %.

**Advantages.** Prevents the slow decay that makes long-lived models worse over time; makes each
release comparable to its predecessor.

**Limitations and risks.** Catastrophic forgetting is easy to miss without the battery; replay of stale
data can cap improvement; repeated fine-tuning on the same benchmark leaks it.

**Evaluation.** Regression battery pass rate per round; benchmark delta; forgetting matrix (capability ×
generation).

**Depends on / complements.** Wraps every stage; the reason the battery exists.

---

## 3. Verifier design for RLVR (and for RFT filtering)

The verifier is the most important component in the second half of the programme. A weak verifier turns
RLVR into an optimiser for the weakness.

### 3.1 Signal hierarchy

| Rank | Signal | Strength | Weakness |
|------|--------|----------|----------|
| 1 | Compilation / typecheck | Binary, cheap, ungameable | Says nothing about behaviour |
| 2 | Target test (fail → pass) | Direct evidence of the objective | Visible tests invite overfitting |
| 3 | Hidden test subset | Resists overfitting | Finite; can be memorised over rounds |
| 4 | Regression suite (pass → pass) | Catches collateral damage | Coverage-dependent |
| 5 | Property / metamorphic tests | Resists hardcoding | Harder to author |
| 6 | Mutation testing | Measures test *quality*, not solution quality | Expensive |
| 7 | Static analysis delta | Catches style/type regressions | Gameable by suppression comments |
| 8 | Rubric judgement | Only option for design quality | Noisy; needs calibration |

### 3.2 Anti-gaming rules

1. **Test integrity diff check.** Any change to test files, harness, or fixtures in the model's patch is
   rejected or heavily penalised.
2. **Fail-to-pass is required, not "all green".** The target test must transition red → green.
3. **Pass-to-pass must hold.** Regression failures subtract.
4. **Hidden test rotation.** Each round uses a held-out subset; the visible subset changes so that
   memorised answers stop paying.
5. **Variant inputs.** Property-based or randomised inputs for tasks where hardcoding is plausible.
6. **Mutation score floor.** A task whose tests fail to kill simple mutants is removed from the reward
   set — its tests cannot discriminate.
7. **All-pass / all-fail filtering.** Prompts where every rollout passes (or every rollout fails) carry
   no learning signal; exclude them from the gradient rather than letting them add noise.
8. **Fresh container per attempt**, harness mounted read-only, no network unless the task declares it.
9. **Reward accounting.** Log every component separately, so a rising total cannot hide a collapsing
   component.

### 3.3 What "superficial success" looks like, and the counter

| Superficial success | Counter-measure |
|---------------------|-----------------|
| Deleting or weakening tests | Test-integrity diff check; hidden tests outside the workspace |
| Hardcoding expected outputs | Variant inputs; property tests |
| Empty or trivial patch | Require the target test to flip red → green |
| Editing the harness | Read-only harness; fresh container |
| Overfitting visible tests | Hidden rotation; held-out repositories |
| Inflating explanations | Rubric weight capped at 5 %; length guard |
| Exploiting flaky tests | Quarantine tasks whose reference solution is flaky |

## 4. Adoption triage

| Technique | Verdict | Stage | Why |
|-----------|---------|-------|-----|
| PEFT / LoRA / QLoRA | **Adopt now** | all | Makes every experiment affordable; no capability cost |
| SFT | **Adopt now** | S2 | Only stage that installs the protocol |
| Multi-task mixing | **Adopt now** | S2 | Structural requirement for one deployable model |
| Curriculum ordering | **Adopt now** | S2 | Free; improves stability |
| Synthetic data (verifier-filtered) | **Adopt now, with provenance** | S2 | Needed for F5/F6 volume |
| Rejection fine-tuning (RFT) | **Adopt early** | S2.5 | Best capability-per-GPU-hour after SFT |
| DPO / KTO | **Adopt after RFT** | S3 | Suppresses failures that RFT cannot |
| ORPO | **Evaluate as DPO alternative** | S3 | Cheapest when VRAM-bound |
| Continual learning (replay + battery) | **Adopt as discipline** | S5 | Prevents silent decay |
| Distillation (bootstrap) | **Postpone** | P2.5 | Unblocks pipeline work on small hardware |
| Distillation (compression) | **Postpone** | after S4 | Needs something worth compressing |
| DAPT / CPT | **Postpone** | S1 | Only if ablation shows a domain gap (D7) |
| RLAIF | **Narrow scope** | S3+ | Explanations only; judge must be calibrated |
| RLVR | **Postpone** | S4 | Needs a hardened verifier and rollout budget |
| GRPO / RLOO | **Postpone** | S4 | Machinery for RLVR; GRPO preferred |
| PPO | **Not for free tiers** | S4 | Critic memory; GRPO dominates on this hardware |
| RLHF (human reward model) | **Not worthwhile** | — | Label cost high, signal weaker than a compiler |
| Contrastive learning | **Defer** | — | Only if retrieval is measured as the bottleneck |
| Self-distillation (logit-only) | **Not worthwhile** | — | Verifier-filtered RFT captures the gain |
| From-scratch pretraining | **Rejected** | — | Compute and data orders of magnitude short |
| Architecture research (MoE, etc.) | **Out of scope** | — | Selection criterion (D1), not a technique |

## 5. Open questions raised by this chapter

| ID | Question | Recorded in |
|----|----------|-------------|
| D17 | Should RFT be a first-class stage (S2.5) with its own gate? | §12, registry |
| D18 | Synthetic-data generation policy and self-training limits | §2.5, registry |
| D19 | Distillation: bootstrap only, compression only, or both? | §2.14, registry |
| D20 | Continual-learning mechanism: replay vs. adapter lineage vs. full retrain | §2.16, registry |
| D21 | RLAIF scope: which dimensions may be judge-scored? | §2.11, registry |
| D22 | Verifier hardening standard (mutation floor, hidden rotation cadence) | §3, registry |
| D23 | Contrastive retrieval: in scope or deferred indefinitely? | §2.15, registry |

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial catalogue: five-axis taxonomy, 21 technique cards, verifier design, triage, D17–D23. |
