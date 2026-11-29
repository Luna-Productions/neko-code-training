# Experiments

Every training or evaluation run produces an immutable record. Principle P8 ("measured, not assumed")
is only meaningful if the measurement is written down in a form that can be compared later.

## Registry

`registry.jsonl` — one JSON object per line, append-only. Never edit a past line; to correct a run,
append a new record with `supersedes` set.

## Required fields

| Field | Meaning |
|-------|---------|
| `run_id` | `R-<zero-padded sequence>` |
| `started_at`, `finished_at` | ISO 8601 UTC |
| `stage` | `S0`–`S5` |
| `kind` | `probe`, `smoke`, `sft`, `dpo`, `rl`, `eval`, `data` |
| `platform` | `local`, `colab`, `kaggle` |
| `accelerator` | GPU name and VRAM, or `none` |
| `base_model` | Model identifier and revision, or `n/a` |
| `dataset_manifest` | Manifest sha256, or `n/a` |
| `config_sha256` | Hash of the resolved config |
| `git_commit` | Commit of this repository |
| `seed` | Integer |
| `metrics` | Object; empty for infrastructure runs |
| `outcome` | `completed`, `aborted`, `failed` |
| `notes` | What was learned; failures are the most valuable entries |

## Rules

1. The record is created **before** the run starts, with `outcome: aborted` as the default; it is
   updated to its final value afterwards.
2. A result that is not in the registry does not exist for decision purposes.
3. Comparisons require identical `dataset_manifest`, `config_sha256` except the varied field, and the
   same evaluation set.
4. Runs that fail for environmental reasons (session killed, OOM) are recorded as `aborted`, never
   silently dropped — they are the evidence for session budgeting.

## Reporting

Aggregate reports live in `reports/` as generated markdown; they are derived from the registry, not
maintained by hand.
