# 02 — Dataset Architecture

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §5.
Machine-readable schema: [`../datasets/schema/record.schema.json`](../datasets/schema/record.schema.json).
Validator: [`../datasets/tools/validate_dataset.py`](../datasets/tools/validate_dataset.py).

## 1. Why the atom is not a snippet

A snippet dataset teaches token statistics. It cannot teach that a function is called from a
background thread, that a build flag changes behaviour, or that the "obvious" fix violates an
invariant documented two directories away. Those facts live in *relations between artefacts*, so the
unit of data must carry:

- a **pinned repository state** (URL + commit), so the record is reproducible;
- the **task** as an engineering request, not a docstring-to-body mapping;
- a **trajectory** that shows the investigation, not only the final diff;
- **evidence** references that a machine can check;
- a **verification** result from the strongest available signal;
- **provenance and licence** metadata.

## 2. Record format

One record = one JSON object per line (JSONL). See the schema for the full definition; the essential
fields:

```json
{
  "id": "neko-debug-000123",
  "schema_version": "1.0",
  "family": "debugging",
  "capabilities": ["debugging_root_cause"],
  "languages": ["rust"],
  "difficulty": 3,
  "repository": {
    "url": "https://github.com/owner/project",
    "commit": "9f2c1ab",
    "license": "MIT",
    "license_class": "permissive"
  },
  "task": {
    "prompt": "Intermittent panics under load in the connection pool...",
    "kind": "diagnose_and_fix",
    "acceptance": { "commands": ["cargo test --all"], "tests": ["pool::stress"] }
  },
  "trajectory": [
    { "role": "assistant", "kind": "observe", "content": "...", "evidence_refs": ["e1"] },
    { "role": "tool", "kind": "grep", "content": "..." },
    { "role": "assistant", "kind": "hypothesis", "content": "...", "evidence_refs": ["e1", "e2"] }
  ],
  "evidence": [
    { "id": "e1", "path": "src/pool.rs", "lines": "118-140", "kind": "source" },
    { "id": "e2", "kind": "command_output", "quote": "thread 'main' panicked at src/pool.rs:131" }
  ],
  "claims": [
    { "text": "The guard is dropped before the await point", "type": "fact", "evidence_refs": ["e1"] },
    { "text": "This is the only such site", "type": "inference", "evidence_refs": ["e1"] }
  ],
  "verification": { "signal": "tests", "command": "cargo test --all", "result": "pass" },
  "provenance": {
    "source": "repo_snapshot",
    "collected_at": "2026-11-29",
    "generator": { "kind": "open_model", "name": "local", "version": "pending" },
    "human_reviewed": true
  },
  "license": { "spdx": "MIT", "redistribution": "allowed" },
  "split": "train",
  "dedup": { "content_hash": "sha256:..." },
  "scan": { "secret_status": "clean", "pii_status": "clean", "scanner_version": "1" }
}
```

Design notes:

- **`evidence_refs` are machine-checkable.** Every claim must resolve to evidence entries, and every
  evidence entry of kind `source` must name a path. This is what makes P1 auditable rather than
  aspirational.
- **`claims[].type`** is the fact/inference/unknown trichotomy. Records where nothing is labelled
  `unknown` are suspicious: real investigations have gaps.
- **`verification.signal`** records *which* rung of the ladder (P3) was used, so aggregate statistics
  cannot be inflated by mixing rubric-only and test-verified tasks.
- **`license_class`** (`permissive`, `weak_copyleft`, `strong_copyleft`, `unknown`) drives what may be
  redistributed verbatim versus analysed only.

## 3. The ten dataset families

| # | Family | Purpose | Construction | Primary verification |
|---|--------|---------|--------------|----------------------|
| F1 | Programming fundamentals | Semantics, types, memory, concurrency primitives | Curated exercises + compiler feedback loops | Compile + tests |
| F2 | Language specialisation | Depth in each primary language | Idiomatic tasks per language, borrow-checker/concurrency/GC traps | Per-language toolchain |
| F3 | Software architecture | Design, boundaries, trade-offs | Real design discussions, refactor proposals, ADR-style tasks | Rubric + reviewer |
| F4 | Repository comprehension | Navigation, structure, data flow | Comprehension questions with mandatory citations | Citation precision |
| F5 | Multi-file modification | Coordinated changes across modules | Real commits reverted into tasks | Build + tests + regression |
| F6 | Debugging and testing | Root-cause investigation, test design | Fault injection, bug-fix commits, failing CI artefacts | Failing→passing test |
| F7 | Documentation analysis | Reading specs, issues, RFCs, changelogs | Spec-to-implementation tasks, changelog impact analysis | Citation + behaviour |
| F8 | Engineering investigation | Evidence-driven diagnosis without a known fix | Incident-style prompts from real artefacts | Cause identification |
| F9 | Technical decision-making | Comparing approaches, risk assessment | Paired proposals with recorded outcomes | Rubric + outcome |
| F10 | Cross-language interoperability | FFI, bindings, protocol boundaries | C ABI, PyO3, JNI, P/Invoke, WASM tasks | Build across boundary + tests |

### 3.1 Family construction procedures

**F5 / F6 — derive from real commits.** The highest-fidelity source is the repository's own history:
take commit `C` that fixed a defect, check out `C^`, keep `C`'s tests as hidden acceptance, and use
`C`'s message and diff as the reference solution. This yields a task whose acceptance is executable
and whose difficulty is real. Guard rails:

- exclude commits that only bump versions or reformat;
- exclude commits whose diff is dominated by generated files or lockfiles;
- require the pre-state to build, otherwise the task is an environment problem, not a reasoning task;
- keep the reference diff out of the training record (it is the answer key).

**F4 / F8 — synthesis with citation obligations.** Generate questions from a repository index
(symbols, call graph, build graph) and require the answer to cite `path:line`. Reject any generated
question whose answer is not verifiable against the index; this kills hallucinated prompts early.

**F9 — paired proposals.** For a real decision (library choice, layering change, cache strategy),
construct one proposal consistent with the codebase's constraints and one that is locally plausible
but violates a constraint (a blocked dependency, a platform limitation, a performance budget). The
pair trains discrimination, not verbosity.

**F10 — boundary tasks.** Choose a real boundary in a real project: a `extern "C"` surface, a
`#[pyfunction]`, a `[DllImport]`, a JNI class. The task is a change that must remain ABI-compatible;
verification builds both sides and runs the boundary test.

### 3.2 Size targets

Absolute counts are deliberately not fixed before the S0 inventory. Targets are **relative weights**
of the SFT mixture (D4/D5 pending), to be revised once token counts are measured:

| Family | Weight | Rationale |
|--------|--------|-----------|
| F5 Multi-file modification | 20 % | The core deliverable capability |
| F6 Debugging and testing | 15 % | Root-cause reasoning is the differentiator |
| F4 Repository comprehension | 15 % | Prerequisite for F5/F6 at repo scale |
| F2 Language specialisation | 12 % | Depth per primary language |
| F1 Fundamentals | 10 % | Prevents semantic gaps that surface as subtle bugs |
| F8 Engineering investigation | 8 % | Long-horizon evidence chains |
| F3 Architecture | 7 % | Low volume, high value; rubric-scored |
| F7 Documentation analysis | 6 % | Spec compliance and changelog impact |
| F10 Interoperability | 4 % | Narrow but distinctive |
| F9 Technical decision-making | 3 % | Mostly used at S3, not S2 |

## 4. Difficulty ladder

Difficulty is a property of the *task*, not of the answer length.

| Level | Definition | Typical scope |
|-------|------------|---------------|
| 1 | Single function or file, complete local context, unambiguous | One module |
| 2 | Single module, requires reading 2–5 files, some indirection | One crate/package |
| 3 | Multi-module, requires understanding a contract and its callers | One project |
| 4 | Repository-scale, cross-module or cross-language, incomplete information | Multi-project |
| 5 | Ambiguous, conflicting evidence, or architectural trade-offs with no unique answer | Monorepo / system |

Curriculum: S2 trains mostly at levels 1–3 with a tail at 4; S3/S4 concentrate on 4–5 where
discrimination and verification are hardest.

## 5. Splits and contamination control

1. **Split by repository, never by record.** All records from a repository share one split. A model
   that memorised `src/pool.rs` in training must not be evaluated on a sibling task in the same repo.
2. **Holdout repositories.** The benchmark's T3–T5 tiers draw from repositories never seen in
   training, including repositories created after the base model's training cut-off where possible.
3. **Time slicing.** For a repository used in training, evaluation uses later commits only.
4. **Canary strings.** Injected into training corpora; presence in benchmark outputs indicates
   leakage.
5. **Near-duplicate suppression across splits.** Two forks of the same project are one repository for
   split purposes.
6. **Answer-key separation.** Reference diffs and hidden tests live outside the training records and
   are referenced by hash.

The validator enforces rules 1 and 5 mechanically (`validate_dataset.py --check-splits`).

## 6. Quality gates

A record enters a dataset only if all gates pass:

| Gate | Check | Enforced by |
|------|-------|-------------|
| G1 Schema | All required fields, enums valid | validator |
| G2 Provenance | Source, commit, collection date, generator recorded | validator |
| G3 Licence | `license_class` consistent with `redistribution` policy | validator |
| G4 Secrets | `secret_status` in {clean, redacted}; no credential patterns in text | validator + scanner |
| G5 PII | `pii_status` in {clean, redacted} | validator + scanner |
| G6 Dedup | `content_hash` unique; near-duplicate cluster assigned | validator |
| G7 Evidence | Every claim resolves to existing evidence; source evidence has a path | validator |
| G8 Verification | Signal recorded; `pass` only when a command is present | validator |
| G9 Human review | Reviewer id and score present for difficulty ≥ 4 | validator |
| G10 Split integrity | Repository not shared across train/holdout | validator (`--check-splits`) |

## 7. Generating trajectories without proprietary teachers

P7 forbids proprietary teacher models. Trajectories are therefore produced by a mix of:

1. **Real history replay** — the strongest source: human commits, review comments, and CI logs.
2. **Deterministic tool exploration** — build/test/static-analysis output captured automatically
   gives ground-truth observations for free.
3. **Self-hosted open models** — candidate trajectories from open-weight models run locally, filtered
   by executable verification (a trajectory is kept only if it reaches a passing state).
4. **Human authorship** — for F3/F9 where no executable signal exists.

Filtering by execution, not by a judge's opinion, is what keeps the corpus honest and keeps the
programme independent.

## 8. Dataset versioning

- Records are immutable; corrections create new ids and retire the old ones.
- Each published dataset is a **manifest**: `{name, version, created_at, record_count, token_count,
  sha256, family_mix, language_mix, difficulty_mix, split_hashes}`.
- Training runs reference manifest hashes, never "the latest file".

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter; ten families; gates G1–G10. |
