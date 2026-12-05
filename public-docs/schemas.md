# Public schemas and contracts

The public repository publishes the data and evaluation interfaces, not the private training data.

| Schema | Purpose |
|---|---|
| `datasets/schema/record.schema.json` | Accepted training-record shape |
| `datasets/schema/candidate.schema.json` | Candidate-record shape |
| `benchmarks/schema/task.schema.json` | Public benchmark-task shape |
| `experiments/schema/run-record.schema.json` | Experiment run-record shape |

## Validation

```bash
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl
python datasets/tools/validate_inventory.py
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
python -m neko.bench validate
python -m neko.models validate
```

Schemas are versioned. A breaking change creates a new schema version and a new migration note. The
public examples are illustrative; they are not a training dataset.

Schema 1.1 replaces the `multi_file_change` capability with `cross_repo_context`. Multi-file editing
is now a workflow baseline rather than a capability tag. Schema 1.0 records remain historical; new
records and benchmark tasks use 1.1.

## Multi-repository tasks

A benchmark task normally has one `repository`. A cross-repository task adds
`related_repositories`, each with a unique `name`, a pinned `base_commit`, and either a `url` or a
repository-relative `local_path`. When related repositories are present, the primary repository must
also declare a `name`; the workspace materialises every repository side by side, initialises one
baseline, and applies patches across the resulting tree.
`cross_repo_context` requires at least one related repository; related repositories require that
capability. Multi-file editing alone does not require a special capability.

Dataset records and candidates use the same primary-plus-related shape: `repository` is the primary
anchor and `related_repositories` is optional. The validator applies licence posture to every
repository and treats the whole set as one split cluster, so a related repository cannot leak across
train, validation, and test.

## Provenance

Every synthetic record carries a `provenance.teacher` block with provider, model id/version,
generation date, prompt reference, usage permission, and licence. Accepted records require a permitted
usage. The public validator enforces the shape and the permission; the private policy decides which
teacher is permitted.
