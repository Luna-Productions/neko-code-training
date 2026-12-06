# Datasets

Record schema, governance gates, and validator for Neko Code training data.

- Architecture and family taxonomy: [`../public-docs/schemas.md`](../public-docs/schemas.md)
- Governance rules: [`../public-docs/schemas.md`](../public-docs/schemas.md)

## Files

| Path | Purpose |
|------|---------|
| `schema/record.schema.json` | JSON Schema (Draft 2020-12) for one training record |
| `tools/validate_dataset.py` | Schema check plus governance gates G1–G10 |
| `examples/records.jsonl` | Three records (debugging, comprehension, interoperability) that pass every gate |

## Record identity and hashing

`content_hash` is the SHA-256 of the record's canonical JSON with `dedup.content_hash` set to the
empty string:

```python
canonical = json.dumps(record | {"dedup": {"content_hash": ""}},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False)
content_hash = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
```

Canonicalisation is fixed so that re-serialising a record never changes its hash. Any change to record
content requires a new `id`; records are immutable.

## Validator

```bash
python datasets/tools/validate_dataset.py records.jsonl
python datasets/tools/validate_dataset.py records.jsonl --manifest manifest.json
python datasets/tools/validate_dataset.py records.jsonl --strict        # warnings fail
python datasets/tools/validate_dataset.py records.jsonl --json          # machine-readable
python datasets/tools/validate_dataset.py records.jsonl --no-check-splits
```

Exit codes: `0` clean, `1` violations, `2` usage or missing dependency.

### What it enforces

| Code | Meaning |
|------|---------|
| `SCHEMA` | Structural or enum violation |
| `LICENSE_UNKNOWN` | Licence class not established (excluded until clarified) |
| `LICENSE_COPYLEFT` | Strong copyleft marked redistributable (decision D11) |
| `SCAN_QUARANTINED` | Secrets or PII quarantined the record |
| `EVIDENCE_NO_PATH` / `EVIDENCE_DUP_ID` | Source evidence must name a path; ids must be unique |
| `CLAIM_REF_UNRESOLVED` / `STEP_REF_UNRESOLVED` | A reference points to evidence that does not exist |
| `VERIFY_UNSUPPORTED` | `result: pass` without a command or an explicit rubric |
| `REVIEW_REQUIRED` / `REVIEWER_MISSING` | Difficulty ≥ 4 needs human review and a reviewer id |
| `DUP_ID` / `DUP_CONTENT` | Duplicate records |
| `SPLIT_REPO_LEAK` | One repository appears in more than one split |
| `SPLIT_CLUSTER_LEAK` | A near-duplicate cluster spans splits |

Warnings (non-fatal unless `--strict`): `VERIFY_WEAK`, `LICENSE_WEAK_COPYLEFT`,
`FAMILY_CAPABILITY`, `NO_INFERENCE_LABELS`.

`NO_INFERENCE_LABELS` exists because principle P4 treats uncertainty as a first-class output: a
difficulty-4 record whose claims are all labelled `fact` is usually under-analysed, not unusually
certain.

## Manifest

`--manifest` writes a dataset manifest with the file hash, record and token counts, and histograms of
families, languages, difficulty, splits, licence classes, and verification signals. Training runs
reference the manifest hash, never "the latest file".

## Production pipeline

The executable data pipeline and the seed corpus inventory are private and live in
`Luna-Productions/luna-1` under `training/`. This repository keeps the public schemas, the generic
inventory validator, and synthetic examples; it does not contain the pipeline implementation,
private corpus manifests, or generated records.

Candidates use `schema/candidate.schema.json`; records keep using `schema/record.schema.json`,
unchanged. The reason for two schemas is in `public-docs/architecture.md` section 5.1.
