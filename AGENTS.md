# AGENTS.md

Instructions for anyone (human or agent) working in this repository.

## What this repository is

The public documentation, schema, benchmark, and verification project for Neko Code Luna 1. It is
**not** the private training implementation, the model, the agent runtime, or a product.

Private training implementation, restricted data preparation, private datasets and manifests,
internal experiment material, and model artifacts belong to `Luna-Productions/luna-1`. Do not add them here.

## Commands

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
python -m neko.bench validate
python -m neko.models validate
python -m neko.regression coverage
python scripts/check_docs.py
python scripts/check_restricted.py
python scripts/make_fixture_submissions.py --check
python -m ruff check .
python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md
```

## Conventions

- `SPECIFICATION.md` is normative. Public chapters in `public-docs/` defer to it; on conflict, fix the chapter.
- Decision states live only in `SPECIFICATION.md` §12. Public chapters record status and general
  method; detailed D1–D28 analysis, teacher information, and evaluation design are private. Do not
  silently settle an open decision in code or prose.
- Every factual claim is cited, measured, or marked `unverified`. Do not turn an estimate into a fact.
- Records are immutable: correct by creating a new `id`, not by editing history.
- Tools under `datasets/tools/` and `platforms/` must run with the standard library only, except
  `validate_dataset.py`, which may use `jsonschema`.
- Never commit credentials, private datasets, dataset manifests, checkpoints, or notebook outputs.
- Public tests must run from this checkout alone. They must not import or read private `luna-1` paths.
- Add tests for any new validator rule; a rule without a failing-case test will rot.
- External commands go through `neko/proc.py` as argv lists; `shell=True` is banned and CI enforces it.
- Nothing executes repository code without a sandbox decision. `--allow-host-execution` is for
  repository-owned fixtures only, and every result record stores the backend it used.
- Never present a heuristic estimate as a measurement. Estimates carry `method: heuristic`.

## Teacher and agent boundaries

- **The teacher policy is public in principle and private in detail.** No proprietary teacher models
  or proprietary AI APIs. Teacher identity, version, configuration, prompts, and deployment are
  private (D26/D28).
- **Teacher selection does not select the student.** The teacher is not the student's base checkpoint;
  D1 and D2 remain open. Do not produce teacher-generated data before the private deployment decision.
- **No OpenAI model outputs** may be introduced as training examples, trajectories, preference labels,
  reward signals, evaluation labels, or dataset-filtering decisions.
- **No external agent** may operate this repository or participate in the Luna 1 training workflow. The
  authorized repository agent performs the work directly; do not delegate it.
- **Every synthetic record carries `provenance.teacher`** with provider, model id/version, generation
  date, prompt reference, usage permission, and licence. See `public-docs/README.md`.
- **Adding another AI teacher is a principle change**, not a pipeline setting. It requires explicit
  owner approval and a formal P7 review.
- **No private chain-of-thought.** Luna 1 is trained for observable investigation, evidence, and
  verification (D27). Do not add requirements to collect, expose, or reproduce hidden reasoning. See
  `public-docs/README.md`.
- **Do not publish internal evaluation identifiers or designs.** Do not add internal scenario names,
  contracts, expected outcomes, thresholds, hidden-test specifications, or private capability plans to
  public files.

## Repository boundary

- This repository owns public data contracts, benchmarks, sanitized evaluation evidence, public
  experiment records, and reviewed public documentation in `public-docs/`. It does not own the
  released model artifacts or the internal documentation, which lives in the private Luna 1 repository.
- Official checkpoints, adapters, tokenizer payloads, model cards, release manifests, and checksums
  belong to the private `Luna-Productions/luna-1` repository. Do not commit them here.
- `neko/platforms/store.py` is transient checkpoint/resume state, not the official artifact store.
- The public `docs/` directory has been migrated in full to the private repository. Do not recreate it
  or link to it from public files.
- A release record must point to the experiment ID, training commit, dataset manifest hash, config
  hash, evaluation run IDs, and artifact checksum. Keep that traceability explicit.
- `Luna-Productions/luna-1` is private and must remain private. See `public-docs/repository-boundary.md`.

## Distribution and intellectual property

- Luna 1 is **Category C — proprietary, permanent**. It must never be published as an open-source
  model. See `public-docs/distribution-policy.md`.
- Do not publish or mirror Luna 1 weights, checkpoints, adapters, tokenizer assets, training
  implementation, private datasets, configurations, internal experiment records, confidential
  evaluation data, or internal technical decisions.
- Source code, weights, inference code, training code, datasets, tokenizer/config, documentation, and
  hosted access are separate release decisions. Opening one does not authorise opening another.
- Do not change repository visibility, create a public artifact, or open a model release. A release
  requires the written review in `public-docs/distribution-policy.md` and explicit owner authorisation.
- Public documentation may describe the policy and non-confidential interfaces. It must not expose
  private implementation or restricted assets.

## Git workflow

- **Commit and push directly. Do not open pull requests.** The owner integrates by pushing, not by
  reviewing PRs.
- Do not open issues as a stand-in for a pull request either. If a change needs discussion, say so in the
  conversation.
- Commit on `main`, then fast-forward the working branch `training-specification-v0.1` to `main`, so the
  two never diverge.
- Commit messages: imperative subject line, body that states what changed and why.

## Style

- Prose: direct, specific, no marketing language. State the trade-off, not just the choice.
- Code: minimal, typed, no comments that restate the code.
- Markdown tables over long bullet lists for enumerable facts.
