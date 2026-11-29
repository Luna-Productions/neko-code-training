# 04 — Repository-Level Intelligence and Investigative Reasoning

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §7.

Two of the programme's highest-value objectives live here. Repository-level training teaches the model
to *navigate* scale; investigative training teaches it to *reason from evidence*. Neither is
achievable by scaling snippet data.

---

# Part A — Repository-level intelligence

## A1. What must be learned

| Object of understanding | Evidence the model must be able to extract |
|-------------------------|---------------------------------------------|
| Files and modules | Purpose, exports, ownership boundaries |
| Symbols | Definitions, references, visibility, generated vs. hand-written |
| Dependency graph | Internal edges, external packages, version constraints |
| Build graph | Targets, features/flags, generated sources, test targets |
| Architectural layers | Which module may depend on which, and where that is enforced |
| Runtime topology | Processes, threads, services, configuration entry points |
| History | Why a construct exists (blame, linked issues, migration commits) |

## A2. Task families

| Family | Task shape | Verification |
|--------|------------|--------------|
| Comprehension | "How does request X reach storage? Cite files." | Citation precision against an index-derived key |
| Architecture mapping | "Describe the layers and the boundary violations." | Reviewer rubric + module-graph check |
| Dependency / impact analysis | "What breaks if the signature of `f` changes?" | Compiler/test result after the change |
| Fault localisation | "Which files must change to fix this failure?" | F1 against the reference change set |
| Multi-file feature | Implement a feature spanning N modules | Build + hidden tests + regression |
| Refactor / codemod | Mechanical change at scale with judgement | Behaviour-preserving test suite |
| Build-system repair | "The build fails; make it work without changing source semantics." | Build success + tests |
| Cross-language change | Change a boundary and both sides | Build both sides + boundary tests |
| Legacy migration | Replace deprecated mechanism across a project | Tests + reviewer rubric |
| Incomplete implementation | Finish a partially implemented module consistently | Tests + consistency checks |

## A3. Ingestion and indexing

Repository-level training depends on a deterministic index, not on the model's memory:

```
clone@pinned-commit
  -> file inventory (language, size, generated?)
  -> symbol index (definitions, references)         [tree-sitter parsers]
  -> import/include graph
  -> build graph (cargo metadata / cmake file API / dotnet sln / gradle / npm workspaces)
  -> test inventory (which tests cover which modules)
  -> docs inventory (README, ADRs, specs, changelogs)
```

Indexes are stored beside the dataset, so every comprehension question is answerable by lookup and
every citation is checkable. Languages without a reliable parser fall back to regex extraction and are
tagged `index_quality: degraded`; those records are excluded from citation-scored families.

## A4. Context strategy

Three candidate strategies, to be settled by ablation (D3):

1. **Retrieval-only.** Small context, model requests files and search results iteratively.
2. **Long-context.** Large window, whole-repository or large-subsystem context.
3. **Hybrid.** Retrieval plus a compact structural summary (module map, key signatures) in the window.

Position: retrieval-first, because repository size grows faster than any context window, and because
the *act of searching* is itself the skill we want. Long context is a tool for dense subsystems, not a
substitute for navigation. This remains an open decision until measured.

## A5. Metrics for repository-level work

| Metric | Definition |
|--------|------------|
| Localisation F1 | Overlap between predicted and reference change sets, at file and symbol level |
| Patch apply rate | Fraction of patches that apply cleanly to the pinned commit |
| Resolve rate | Patch applies, builds, hidden tests pass |
| Regression rate | Previously passing tests that fail after the patch |
| Citation precision | Fraction of citations that point to a line supporting the claim |
| Citation recall | Fraction of reference evidence the model cited |
| Navigation efficiency | Tool calls and tokens per resolved task |

## A6. Scale realism

A monorepo with 10⁵ files cannot be read. The trainable behaviours are therefore: form a plan, sample
evidence, verify hypotheses cheaply (search before reading, read before editing, build before
concluding), and stop when marginal evidence no longer changes the decision. Training data must show
*termination* decisions as explicitly as search decisions.

---

# Part B — Investigative discipline

## B1. The protocol

Every investigation record follows the same eight steps. Each step produces an artefact, which is what
makes the protocol trainable and auditable.

| # | Step | Artefact |
|---|------|----------|
| 1 | Observe | The symptom as reported, verbatim: error text, stack trace, failing command, log excerpt |
| 2 | Investigate | Search and read log: queries issued, files opened, what each established |
| 3 | Understand | Reconstructed contracts: preconditions, invariants, callers, intended behaviour |
| 4 | Hypothesise | One or more candidate causes, each with the evidence that would discriminate it |
| 5 | Compare | Competing fixes/solutions with costs, risks, and scope |
| 6 | Assess risk | Blast radius, compatibility, performance, test coverage of the affected area |
| 7 | Plan | Ordered change list with a verification step after each |
| 8 | Validate | Evidence that the cause was correct and the change is safe |

Steps 1–3 are read-only. This is why a read-only tool profile (D6) can generate most investigation
data cheaply and safely.

## B2. Claim labelling

Every factual statement in a trajectory carries one of three labels:

- **fact** — directly supported by an artefact (file content, command output, documentation quote);
- **inference** — a conclusion drawn from facts, stated with its reasoning;
- **unknown** — not determinable from available evidence, stated with what would settle it.

Training rewards correct labelling and penalises unlabelled assertions. A record whose claims are all
"fact" is a red flag in review: real investigations contain inferences.

## B3. Hypothesis discrimination

The most valuable reasoning signal is *discrimination*, not enumeration. Task construction:

1. Two or more causes are plausible from the symptom alone.
2. A cheap observation separates them (a log line, a config value, a call-site check).
3. The good trajectory performs that observation and commits to one cause.
4. The bad trajectory picks the most familiar cause, or tries fixes until one works.

"Fix by trial" is explicitly labelled a failure mode, even when the final patch is correct, because it
does not generalise and it inflates time and blast radius.

## B4. Calibration and abstention

Dedicated task family: prompts where the repository genuinely lacks the information needed (missing
dependency, undocumented external service, contradictory docs). Rewarded behaviour:

- state precisely what is missing;
- state what evidence would resolve it;
- propose the narrowest safe action (ask, add a probe, read the vendored copy);
- do **not** invent an API, a config key, or a behaviour.

Scored with calibration metrics (see [06](06-evaluation.md) §4).

## B5. Anti-patterns to train against

| Anti-pattern | Why it is wrong | Discriminating signal in data |
|--------------|-----------------|-------------------------------|
| Symptom patching | Fixes the report, not the cause | Cause stated ≠ failing line |
| Shotgun edit | Changes many files hoping one works | Diff size vs. reference; regression rate |
| Ignoring toolchain output | Repeats a failing command unchanged | Build log vs. next action |
| Test deletion / weakening | Converts red to green dishonestly | Test diff inspection |
| Invented API | Hallucinated function or flag | Compile failure on a symbol that does not exist |
| Unbounded reading | Consumes context without narrowing | Tokens per resolved task |
| False confidence | Asserts unknown as fact | Claim labels vs. ground truth |

---

# Part C — Thinker training

## C1. Purpose

Train the *quality of engineering decisions*, not the length of answers. A thinker task has a
decision, competing options, constraints that are not all stated, and consequences that must be
reasoned about.

## C2. Task categories

| Category | What is trained | Example shape |
|----------|-----------------|---------------|
| Decomposition | Split a vague goal into verifiable sub-problems | "Add offline mode" → ordered sub-goals with acceptance |
| Option comparison | Compare approaches on stated criteria | Queue vs. polling vs. webhook; latency/cost/complexity |
| Hidden assumptions | Surface unstated preconditions | "Assume the config is loaded before `main`" is false in this repo |
| Trade-off analysis | Reason about costs that conflict | Throughput vs. memory vs. correctness under failure |
| Conclusion revision | Change position when evidence changes | New log contradicts the initial diagnosis |
| Contradiction detection | Notice mutually inconsistent requirements/docs | Two specs disagree on the retry policy |
| Risk evaluation | Rank blast radius and reversibility | Migration that cannot be rolled back |
| Evidence-based explanation | Justify with artefacts, not authority | Every recommendation cites code or docs |

## C3. Reasoning trace policy

Internal reasoning traces are **not** a deliverable and are not required to be exposed. What is
trained and evaluated:

1. **Behaviour** — the sequence of observations and actions actually taken.
2. **Auditable explanation** — a short, evidence-linked justification of the decision, sufficient for
   a reviewer to check it.

This avoids training the model to produce decorative narration while still making decisions
inspectable. Length is not a reward; a correct decision with a three-line justification beats a
forty-line essay.

## C4. Decision-quality rubric

Used for F3/F9 records and for human review of trajectories. Five dimensions, four anchors each.

| Dimension | 1 (poor) | 2 | 3 | 4 (strong) |
|-----------|----------|---|----|-----------|
| **Evidence grounding** | Assertions without artefacts | Some citations, some unsupported | Most claims cited | Every load-bearing claim cited; unknowns labelled |
| **Problem framing** | Solves the stated wording | Restates the problem | Identifies the real constraint | Reframes correctly and states what is out of scope |
| **Option space** | One option, no comparison | Two options, shallow | Options compared on criteria | Options compared with quantified trade-offs and failure modes |
| **Risk awareness** | None | Mentions risk generically | Names specific risks and affected callers | Quantifies blast radius, reversibility, and detection plan |
| **Decision integrity** | Confident regardless of evidence | Hedges uniformly | Confidence tracks evidence | Revises or abstains exactly when evidence warrants |

Inter-rater agreement target: Cohen's κ ≥ 0.6 before the rubric is used as a reward signal (D10).

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter; protocol, claim labelling, rubric. |
