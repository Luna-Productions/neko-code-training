<p align="center">
  <img src="assets/logo.svg" alt="Neko Code" width="220">
</p>

# Neko Code — Training

[![CI](https://github.com/Luna-Productions/neko-code-training/actions/workflows/ci.yml/badge.svg)](https://github.com/Luna-Productions/neko-code-training/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3-3776AB.svg)](requirements-dev.txt)

Training programme for **Neko Code**, a programming intelligence specialised in large-scale software
engineering and technical investigation.

This repository is the programme's specification and its working scaffolding: the training
philosophy, learning stages, dataset architecture, language specialisation, evaluation design,
platform strategy, and the executable tooling that enforces the data rules. It does **not** contain a
model, an agent runtime, or a user interface — those are out of scope at this stage.

## Repository boundary

This repository owns the public process that produces and evaluates the model. The official model
artifacts — checkpoints, adapters, tokenizer payloads, model cards, release manifests, and checksums —
belong to the private `Luna-Productions/luna-1` repository. Luna 1 is Category C proprietary under
[`public-docs/distribution-policy.md`](public-docs/distribution-policy.md); no public release is authorised. No weights or
checkpoints are stored here. See [`public-docs/repository-boundary.md`](public-docs/repository-boundary.md).

## Start here

| Document | Why read it |
|----------|-------------|
| [`SPECIFICATION.md`](SPECIFICATION.md) | Public normative specification: principles, stages, decision registry |
| [`public-docs/README.md`](public-docs/README.md) | Public documentation index and confidentiality boundary |
| [`public-docs/benchmarks.md`](public-docs/benchmarks.md) | Public benchmark tiers, metrics, task rules, and commands |
| [`public-docs/schemas.md`](public-docs/schemas.md) | Public dataset, task, and run-record schemas |
| [`public-docs/testing.md`](public-docs/testing.md) | How to run tests, validators, and CI checks |
| [`public-docs/architecture.md`](public-docs/architecture.md) | Public repository layout and interfaces |
| [`public-docs/repository-boundary.md`](public-docs/repository-boundary.md) | Public/private responsibility split |
| [`public-docs/distribution-policy.md`](public-docs/distribution-policy.md) | Distribution categories and Luna 1 proprietary status |
| [`public-docs/contributing.md`](public-docs/contributing.md) | Contribution and review rules |

Company-wide status for this and every other project: [Luna Productions documentation](https://luna-productions.github.io/luna-docs/).

## Layout

```
SPECIFICATION.md            normative specification
assets/                     logo (SVG + PNG) and brand notes
public-docs/                reviewed public documentation
datasets/
  schema/                   record and candidate JSON Schemas
  tools/validate_dataset.py schema + governance gate validator
  tools/validate_inventory.py generic seed-inventory validator
  examples/                 three records that pass every gate
benchmarks/
  schema/                   benchmark task JSON Schema
  fixtures/                 executable T1–T5 fixtures
  tasks/                    active tasks and hidden-test assets
  submissions/              reference, noop, and tamper submissions
platforms/
  probe_env.py              environment/GPU probe for local, Colab, Kaggle
  CAPABILITY_MATRIX.md      measured platform capability, one row per probe
experiments/
  registry.jsonl            append-only run registry
  evidence/                 committed summaries for audited runs (not raw results)
  schema/                   run-record JSON Schema
  tools/validate_runs.py    stage-gate validator (baseline, pre-registration, resources)
tests/                      tests for the validator, schemas, and probe
```

## Quick start

```bash
pip install -r requirements-dev.txt

# Validate the example records and emit a manifest
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl --manifest /tmp/manifest.json

# Validate the run registry against the experiment gates
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl

# Probe this machine (on Colab or Kaggle, run the same command)
python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md

# Tests and lint
python -m unittest discover -s tests -v
python -m ruff check .
```

## Run the infrastructure

```bash
python -m unittest discover -s tests            # full suite
python -m neko.bench validate                    # benchmark tasks and coverage
python -m neko.bench run --submissions benchmarks/submissions/reference.jsonl \
    --run-id local-ref --sandbox docker
python -m neko.models feasibility --ram 15 --markdown
python -m neko.regression coverage --markdown
python -m neko.platforms info
python scripts/check_docs.py
```

`--sandbox none` is needed only on machines without Docker or bubblewrap; the
runner refuses non-isolated execution otherwise. The S0 evidence was produced
with `--sandbox docker`. See [`public-docs/architecture.md`](public-docs/architecture.md) §3.

## Status

| Stage | State |
|-------|-------|
| S0 — data and evaluation infrastructure | **Exit gate met; stage not declared complete.** 5/5 exit criteria pass with Docker evidence. Colab and Kaggle probes are inaccessible; see [`public-docs/testing.md`](public-docs/testing.md) §3.3. |
| S1 — domain adaptation | **Preparation started; DAPT blocked.** The public/private boundary is in [`public-docs/repository-boundary.md`](public-docs/repository-boundary.md); private inventory, preparation code, and detailed decision criteria are in `luna-1`. No corpus or tokenizer selected. |
| S2 — SFT | **not started; blocked.** It requires S0 stage completion, dataset v1, and a D1 base-model decision. None exists yet. |
| S2.5 — rejection fine-tuning | not started; needs an S2 checkpoint and a hardened verifier (D17) |
| S3 — preference optimisation | not started; pairs come from S2.5 failures (D8) |
| S4 — RLVR | not started; blocked on verifier hardening and reward-hacking probes (D22) |
| Specialisation | **Luna 1 only (D24)**; Venus postponed |
| Distribution | **Luna 1 is Category C proprietary; no public release** ([`public-docs/distribution-policy.md`](public-docs/distribution-policy.md)) |
| Base model | **DeepSeek family intended (D25); checkpoint not selected** (D1) |
| AI teacher | **Selected; details private (D26)**; deployment and P7 compliance open (D28) |
| Cognitive direction | **Investigate before concluding; verify before asserting (D27)**; no private chain-of-thought |

### S0 exit criteria (verified 2026-12-02)

| Criterion | State | Evidence |
|---|---|---|
| Schemas frozen at version 1 | **Met** | `record`, `candidate`, and `task` require `schema_version: "1.0"`; `run-record` declares the same constant and keeps the field optional for legacy append-only records. |
| Validator rejects every documented failure mode through actual tests | **Met** | `tests/test_pipeline.py` covers G1–G10 rejection and warning codes, including duplicate evidence ids, unresolved trajectory refs, missing reviewer ids, PII quarantine, provenance subfields, weak copyleft, family/capability mismatch, and weak verification. |
| At least one runnable benchmark task per tier T1–T5 | **Met** | `python -m neko.bench validate` reports T1=1, T2=2, T3=5, T4=1, T5=1 (10 tasks). The S0 sign-off evidence used the then-six-task suite. |
| Every required task executes end-to-end inside a sandbox | **Met** | Docker 29.10.1 runs all ten current tasks with `network=none`, `cap-drop=ALL`, and `no-new-privileges`; every result records `sandbox.isolating: true`. The S0 sign-off run covered six tasks. |
| Execution results are recorded | **Met** | `benchmarks/results/s0-eval-2026-12-02/` contains the S0 run; `experiments/registry.jsonl` has probe and eval records. Evidence: [`experiments/evidence/s0-2026-12-02.json`](experiments/evidence/s0-2026-12-02.json) and [`experiments/evidence/eval-batch-2026-12-02.json`](experiments/evidence/eval-batch-2026-12-02.json). |

**S0 stage status.** The exit gate is met, but S0 is not declared fully complete because the Colab and
Kaggle platform probes could not be run: no authenticated notebook session is available. The blocker
and remaining action are recorded in [`public-docs/testing.md`](public-docs/testing.md) §3.3.

### Capability status

Recent cognitive work is specification, curriculum, and benchmark design. It is not evidence that a
model has acquired the capabilities.

| Layer | Current state |
|---|---|
| Specification | Public principles and capability direction are in `SPECIFICATION.md`. The detailed architecture, curriculum, and evaluation design are private. |
| Training objective | The public documentation states the SFT and preference-optimisation method. The detailed curriculum is private. No dataset v1 exists. |
| Benchmark coverage | 10 runnable public tasks cover T1–T5; T5 is a diagnosis task scored by cause accuracy and evidence coverage. Private capability coverage is not published. |
| Implemented infrastructure | Schema metadata, coverage counters, task validation, runner, result persistence, sandbox selection, diagnosis scoring, and S1 corpus preparation exist. No plan/revision trace, documentation corpus, retrieval tool, or repository-navigation loop exists. |
| Measured model capability | **None.** No student checkpoint has been selected, trained, or evaluated. |

## Ground rules

1. Every claim in the documentation is either cited, measured, or marked `unverified`.
2. No proprietary model APIs or proprietary teacher models (principle P7).
3. The teacher policy is public in principle and private in detail (D26). No proprietary teacher models or proprietary AI APIs; no OpenAI outputs or external OpenAI-based agents. Teacher data is gated on the private deployment decision (D28).
4. No training run without a run record (principle P8).
5. No Kaggle or Colab capability is assumed; it is measured by `platforms/probe_env.py`.
6. Investigate before concluding and verify before asserting; do not present unverified claims as facts (P9, D27).
7. Luna 1 is Category C proprietary. Do not publish its weights, adapters, tokenizer, training implementation, private data, configurations, or confidential evaluation material. A release needs the review in [`public-docs/distribution-policy.md`](public-docs/distribution-policy.md) and explicit owner authorisation.

## Licence

The repository contents are Apache-2.0. See [`LICENSE`](LICENSE). That licence does not apply to Luna 1
model weights, adapters, tokenizer assets, or other model artifacts, which are proprietary and are not
distributed by this repository.
