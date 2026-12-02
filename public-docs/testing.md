# Testing and validation

## Unit tests

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The public suite must run from this checkout alone. It must not import or read a private repository.

## Documentation check

```bash
python scripts/check_docs.py
```

The checker verifies relative links, anchors, and that every public chapter is indexed in the README.

## Restricted-content check

```bash
python scripts/check_restricted.py
```

The scanner rejects internal evaluation identifiers, integration scenario identifiers, teacher
identity, private repository paths, OpenAI API integration, credential-like tokens, and private keys.
CI runs it on every push and pull request.

## Dataset and run validation

```bash
python datasets/tools/validate_dataset.py datasets/examples/records.jsonl
python experiments/tools/validate_runs.py --summary experiments/registry.jsonl
python -m neko.bench validate
python -m neko.models validate
python -m neko.regression coverage
python scripts/make_fixture_submissions.py --check
```

## Sandbox

Benchmark execution uses an explicit sandbox decision. Docker runs use `--sandbox docker`; host
execution is limited to repository-owned fixtures and must be requested explicitly. Every result
records the backend it used.
