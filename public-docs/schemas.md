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

## Provenance

Every synthetic record carries a `provenance.teacher` block with provider, model id/version,
generation date, prompt reference, usage permission, and licence. Accepted records require a permitted
usage. The public validator enforces the shape and the permission; the private policy decides which
teacher is permitted.
