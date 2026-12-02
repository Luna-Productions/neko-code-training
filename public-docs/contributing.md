# Contributing

## Rules

1. Every factual claim is cited, measured, or marked `unverified`.
2. Do not add confidential material, teacher details, private evaluation designs, or internal plans.
3. Do not add credentials, private datasets, checkpoints, or notebook outputs.
4. Add a failing-case test for every new validator rule.
5. Keep public tests runnable from this checkout alone.
6. External commands use argv lists; `shell=True` is not permitted.
7. Benchmark execution requires an explicit sandbox decision.
8. A public task must fail before the reference change and pass after it.

## Checks

```bash
python -m unittest discover -s tests -v
python scripts/check_docs.py
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
python -m neko.bench validate
python -m neko.models validate
```
