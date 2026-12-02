# Experiments

Every training or evaluation run produces an immutable record. Principle P8 ("measured, not assumed")
is only meaningful if the measurement is written down in a form that can be compared later.

| File | Purpose |
|------|---------|
| `registry.jsonl` | Append-only log, one JSON object per line |
| `schema/run-record.schema.json` | JSON Schema (2020-12) for a record |
| `tools/validate_runs.py` | Enforces the schema and the stage gates |

## Registry

One JSON object per line, append-only. Never edit a past line; to correct a run, append a new record
with `supersedes` set. Records are created **before** the run starts (`outcome: aborted` by default) and
finalised afterwards.

## Fields

Required for every record: `run_id`, `started_at`, `stage`, `kind`, `platform`, `accelerator`,
`outcome`, `notes`. See the schema for types and enums.

| Field | Meaning |
|-------|---------|
| `run_id` | `R-<six digits>`, unique across the registry |
| `started_at`, `finished_at` | ISO 8601 UTC; `finished_at` is required once `outcome` is `completed` |
| `stage` | `S0`, `S1`, `S2`, `S2.5`, `S3`, `S4`, `S5` |
| `kind` | `probe`, `smoke`, `data`, `eval`, `sft`, `rft`, `dpo`, `orpo`, `kto`, `rl`, `dapt`, `distill` |
| `platform` | `local`, `colab`, `kaggle`, `other` |
| `accelerator` | GPU name and VRAM **as measured**, or `none` |
| `rung` | Hardware rung from [`13`](../public-docs/testing.md) §10, if a GPU was used |
| `base_model` | Model identifier and revision, or `n/a` |
| `dataset_manifest` | Manifest sha256, or `n/a` |
| `config_sha256` | Hash of the **resolved** config |
| `git_commit` | Commit of this repository |
| `seed` | Integer |
| `hypothesis`, `primary_metric`, `decision_rule` | Pre-registration block; required for training kinds |
| `baseline_run_id` | Run this one is compared against; required for training kinds |
| `supersedes` | Earlier record this one corrects |
| `eval.before`, `eval.after` | Same harness, same tasks, pre- and post-stage; required for training kinds |
| `battery` | `{passed, total}` from the 55-task regression battery |
| `resources` | Measured `peak_vram_gb`, `gpu_seconds`, `tokens_per_s`, `oom_events`, …; required for training kinds |
| `verdict` | `promote`, `hold`, `reject`, `n/a` |
| `metrics` | Flat metric name to value |
| `outcome` | `completed`, `aborted`, `failed` |
| `notes` | What was learned; failures are the most valuable entries |

## Gates enforced by the validator

| Gate | Rule |
|------|------|
| E1 | Schema conformance (types, enums, patterns, `additionalProperties: false`) |
| E2 | Unique, well-formed run ids |
| E3 | Training kinds declare a `baseline_run_id` that exists in the registry |
| E4 | Training kinds carry both `eval.before` and `eval.after` |
| E5 | Training kinds carry measured resources (`peak_vram_gb`/`vram_gb`, `gpu_seconds`) |
| E6 | Training kinds carry the pre-registration block |
| E7 | Timestamps parse and are ordered |
| E8 | `supersedes` targets exist and are not self-references |
| E9 | Stage/kind consistency, missing verdict, missing battery (warnings) |
| E10 | A hosted platform cannot run a training kind without an accelerator |

```bash
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
python experiments/tools/validate_runs.py --json --strict experiments/registry.jsonl
```

Exit codes: `0` clean, `1` violations, `2` usage or environment error. `--strict` promotes warnings to
failures.

## Rules

1. A result that is not in the registry does not exist for decision purposes.
2. Comparisons require identical `dataset_manifest` and `config_sha256` except the varied field, and the
   same evaluation set. Two changes at once is not an experiment.
3. Runs that fail for environmental reasons (session killed, OOM) are recorded as `aborted`, never
   silently dropped — they are the evidence for session budgeting.
4. The validator is the floor, not the standard. Pre-registration quality and one-variable discipline
   are reviewed at the gate; they cannot be checked mechanically.

## Reporting

`--summary` prints one row per run with the primary-metric delta, and is the current report. Aggregate
markdown reports will live in `reports/` once a generator exists; they must be derived from the registry,
never maintained by hand.

## Public registry is a sanitized projection

The public registry and evidence files are a sanitized projection of the authoritative private
record. Internal scenario identifiers, teacher details, and restricted rationale are removed before
publication. Metric values and run identifiers are preserved. The authoritative record and the
unsanitized evidence remain in `luna-1`. This is the only permitted exception to the append-only rule:
confidential material is redacted, not rewritten for a different result.
