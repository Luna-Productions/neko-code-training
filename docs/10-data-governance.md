# 10 — Data Governance: Provenance, Licensing, Secrets, PII

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §5 and decision D11.
Enforcement: [`../datasets/tools/validate_dataset.py`](../datasets/tools/validate_dataset.py).

## 1. Why this is a first-class engineering concern

A training corpus is an artefact that will be redistributed, cited, and audited. Retrofitting
provenance after collection is effectively impossible, and a single leaked credential in a published
dataset is a permanent disclosure. Governance is therefore enforced mechanically at record level, not
by policy prose.

## 2. Provenance

Every record carries:

| Field | Meaning |
|-------|---------|
| `provenance.source` | `repo_snapshot`, `commit_history`, `human_authored`, `open_model`, `doc_corpus` |
| `repository.url`, `repository.commit` | Exact upstream state (immutable) |
| `provenance.collected_at` | ISO date of collection |
| `provenance.generator` | For synthesised records: model family, version, prompt id (no proprietary teachers) |
| `provenance.human_reviewed` | Boolean; required `true` for difficulty ≥ 4 |

Rule: a record that cannot name its exact source commit is discarded, not "best-effort".

## 3. Licence classification

| Class | Examples | Permitted use |
|-------|----------|---------------|
| `permissive` | MIT, Apache-2.0, BSD-2/3, ISC, MPL-2.0 (file-level copyleft) | Full: training, derived tasks, redistribution with attribution |
| `weak_copyleft` | LGPL, MPL (module-level) | Training; derived tasks; avoid verbatim redistribution of covered source |
| `strong_copyleft` | GPL-2.0/3.0, AGPL | Analysis-only: comprehension, diagnosis, and derived reasoning; no verbatim code redistribution in datasets or model outputs by construction |
| `unknown` | No licence file, ambiguous headers | Excluded until clarified |

Enforcement in the validator:

- `strong_copyleft` + `redistribution: allowed` → rejected.
- `unknown` → rejected.
- `weak_copyleft` + `redistribution: allowed` → warning requiring a note.

**Important limitation.** This table encodes an engineering risk posture, not legal advice. Whether
training on copyleft code produces derivative outputs is a legal question outside this document's
competence; a legal review is a prerequisite for distributing weights or datasets (D11).

## 4. Secrets and credentials

The corpus is scanned before and after record construction.

Patterns (non-exhaustive, ordered by risk): private key blocks, cloud access keys, `AKIA`-style IDs,
GitHub/GitLab tokens, bearer tokens in config, `.env` contents, database URLs with inline passwords,
high-entropy strings in assignment position, service-account JSON.

Handling:

1. `secret_status = quarantined` → record removed from the pipeline and logged.
2. `secret_status = redacted` → record retained with the span replaced by a stable placeholder, and the
   redaction recorded (`scan.findings`).
3. Any credential found is **never** copied into logs, issues, or the repository. Report only the path
   and pattern class.

## 5. Personal data

- Scan for emails, phone numbers, home addresses, and personal identifiers in code comments, commit
  messages, and issue text.
- Prefer synthetic replacements over deletion so the record stays useful.
- `pii_status` must be `clean` or `redacted`.
- Public-figure or organisational emails in licence headers are not personal data in this context;
  the scanner distinguishes header boilerplate from free-text.

## 6. Deduplication

Three levels:

| Level | Method | Purpose |
|-------|--------|---------|
| Exact | sha256 of normalised content | Remove identical records |
| Near-duplicate | shingle/MinHash over code tokens (not whitespace) | Remove forks and reformatted copies |
| Semantic | Optional embedding similarity (CPU-feasible at small scale) | Remove paraphrased tasks |

Cross-split duplicates are a correctness bug: they inflate evaluation scores. The validator enforces
that a repository's records share one split, and that a near-duplicate cluster does not span splits.

## 7. Dataset cards

Every published dataset ships a card containing: purpose, families and counts, language histogram,
difficulty histogram, licence class histogram, provenance summary, known limitations, contamination
controls, and the manifest hash. The card is generated from the manifest, not written by hand, so it
cannot drift.

## 8. Retention and access

| Artefact | Location | Access |
|----------|----------|--------|
| Raw corpus snapshots | Local / Hub private | Restricted |
| Records (JSONL) | Hub private, versioned | Restricted until licence review |
| Manifests | This repository | Public (metadata only) |
| Benchmark tasks (public subset) | This repository | Public |
| Benchmark holdout | Private store | Restricted |
| Run records | This repository (`experiments/`) | Public |

## 9. Takedown

A documented path for rights-holders: contact, verification, removal from future manifests, and a note
in the changelog. Removal does not silently rewrite history; it creates a new manifest version with the
records retired.

## 10. Prohibited practices

- Scraping private repositories or data behind authentication without explicit permission.
- Publishing a dataset without a licence histogram.
- Using a proprietary model as a teacher or judge (violates P7).
- Storing credentials in notebooks, configs, or example records.
- Presenting licence risk as settled legal fact.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter. |
