<p align="center">
  <img src="assets/logo.svg" alt="Neko Code" width="220">
</p>

# Neko Code — Training

Training programme for **Neko Code**, a programming intelligence specialised in large-scale software
engineering and technical investigation.

This repository is the programme's specification and its working scaffolding: the training
philosophy, learning stages, dataset architecture, language specialisation, evaluation design,
platform strategy, and the executable tooling that enforces the data rules. It does **not** contain a
model, an agent runtime, or a user interface — those are out of scope at this stage.

## Start here

| Document | Why read it |
|----------|-------------|
| [`SPECIFICATION.md`](SPECIFICATION.md) | The normative specification: principles, stages, decision registry |
| [`docs/01-philosophy-and-stages.md`](docs/01-philosophy-and-stages.md) | What "understanding" means as a measurable target |
| [`docs/02-dataset-architecture.md`](docs/02-dataset-architecture.md) | Record format, ten dataset families, quality gates |
| [`docs/03-language-specialization.md`](docs/03-language-specialization.md) | Six primary languages and their verification toolchains |
| [`docs/04-repository-and-investigation.md`](docs/04-repository-and-investigation.md) | Repository-scale tasks, the investigation protocol, thinker training |
| [`docs/05-sft-and-rl.md`](docs/05-sft-and-rl.md) | SFT objective and masking, RL rewards and reward hacking |
| [`docs/06-evaluation.md`](docs/06-evaluation.md) | NekoBench tiers, metrics, contamination control |
| [`docs/07-platforms-and-hardware.md`](docs/07-platforms-and-hardware.md) | Local / Colab / Kaggle roles, verified limits, compute budgeting |
| [`docs/08-roadmap.md`](docs/08-roadmap.md) | Phases P0–P6 with exit gates |
| [`docs/09-open-decisions.md`](docs/09-open-decisions.md) | The fourteen open decisions and what would settle each |
| [`docs/10-data-governance.md`](docs/10-data-governance.md) | Provenance, licensing, secrets, PII, dedup |

## Layout

```
SPECIFICATION.md            normative specification
assets/                     logo (SVG + PNG) and brand notes
docs/                       chapters 01-10
datasets/
  schema/                   record JSON Schema
  tools/validate_dataset.py schema + governance gate validator
  examples/                 three records that pass every gate
benchmarks/
  schema/                   benchmark task JSON Schema
  examples/                 T1, T3 and T5 example tasks
platforms/
  probe_env.py              environment/GPU probe for local, Colab, Kaggle
  CAPABILITY_MATRIX.md      measured platform capability, one row per probe
experiments/                run registry and run-record template
tests/                      tests for the validator, schemas, and probe
```

## Quick start

```bash
pip install -r requirements-dev.txt

# Validate the example records and emit a manifest
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl --manifest /tmp/manifest.json

# Probe this machine (on Colab or Kaggle, run the same command)
python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md

# Tests
python -m unittest discover -s tests -v
```

## Status

| Stage | State |
|-------|-------|
| S0 — data and evaluation infrastructure | in progress (specification, schemas, validator, probe done) |
| S1 — domain adaptation | not started; decision D7 open |
| S2 — SFT | not started; blocked on D1 (base model) |
| S3 — preference optimisation | not started |
| S4 — RL | not started; blocked on verifier reliability and reward-hacking probes |
| Base model | **not selected** (D1) |

## Ground rules

1. Every claim in the documentation is either cited, measured, or marked `unverified`.
2. No proprietary model APIs or proprietary teacher models (principle P7).
3. No training run without a run record (principle P8).
4. No Kaggle or Colab capability is assumed; it is measured by `platforms/probe_env.py`.

## Licence

Apache-2.0. See [`LICENSE`](LICENSE).
