# AGENTS.md

Instructions for anyone (human or agent) working in this repository.

## What this repository is

The specification and data tooling for the Neko Code training programme. It is **not** the model, the
agent runtime, or a product. Do not add runtime, CLI, or UI code here.

## Commands

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl
python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md
```

## Conventions

- `SPECIFICATION.md` is normative. Chapters in `docs/` defer to it; on conflict, fix the chapter.
- Decision states live only in `SPECIFICATION.md` §12 and `docs/09-open-decisions.md`. Do not silently
  settle an open decision (D1–D14) in code or prose.
- Every factual claim is cited, measured, or marked `unverified`. Do not turn an estimate into a fact.
- Records are immutable: correct by creating a new `id`, not by editing history.
- Tools under `datasets/tools/` and `platforms/` must run with the standard library only, except
  `validate_dataset.py`, which may use `jsonschema`.
- Never commit credentials, datasets, checkpoints, or notebook outputs.
- Add tests for any new validator rule; a rule without a failing-case test will rot.

## Style

- Prose: direct, specific, no marketing language. State the trade-off, not just the choice.
- Code: minimal, typed, no comments that restate the code.
- Markdown tables over long bullet lists for enumerable facts.
