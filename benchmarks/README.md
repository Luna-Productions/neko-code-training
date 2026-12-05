# NekoBench

Benchmark for Neko Code: repository-scale software engineering and technical investigation.

- Design, metrics, contamination control: [`../public-docs/benchmarks.md`](../public-docs/benchmarks.md)
- Task schema: [`schema/task.schema.json`](schema/task.schema.json)
- Example tasks: [`examples/tasks.jsonl`](examples/tasks.jsonl) — one T1, one T3, one T4 (cross-repository draft), one T5

## Tiers

| Tier | Scope | Primary metric |
|------|-------|----------------|
| T1 | Single unit, complete context | `resolve_rate` |
| T2 | Multi-file, one project | `resolve_rate` |
| T3 | Repo-scale, navigation required | `resolve_rate` + `localisation` |
| T4 | Cross-repository / cross-language | executable contract constraints + build/tests on each side |
| T5 | Investigation from artefacts | `cause_accuracy` + evidence coverage |

## Authoring rules

1. The task must be **solvable**: the reference solution passes and the pre-state fails the target test.
2. Exactly one acceptance signal in `acceptance`, plus an optional `regression` suite.
3. `base_commit` pins the repository; the fix commit never appears in the workspace.
4. No network access at scoring time unless vendored.
5. Declare `difficulty`, `tier`, `languages`, `capabilities`, `license`, and `contamination`.
6. Public tasks do not carry internal evaluation identifiers, scenario names, expected outcomes,
   thresholds, or private capability metadata.
7. A multi-repository task declares `related_repositories`, pins every revision, and verifies the
   contract on both sides. Multi-file editing alone is a workflow expectation, not a capability tag.
7. A task whose acceptance is flaky under repeated runs of the reference solution is quarantined, not
   counted.

## Validation

```bash
python - <<'PY'
import json, jsonschema
schema = json.load(open("benchmarks/schema/task.schema.json"))
cls = jsonschema.validators.validator_for(schema)
for line in open("benchmarks/examples/tasks.jsonl"):
    cls(schema).validate(json.loads(line))
print("ok")
PY
```

## Status

Runnable tasks: **10** — T1=1, T2=2, T3=5, T4=1, T5=1. The S0 exit gate ("at least one runnable task
per tier") is met. The cross-repository example `neko-t4-0012` is `status: draft` and is not counted;
the workspace can materialise multiple pinned repositories, but no runnable cross-repository task has
been promoted yet. Targets are 300 T1 / 250 T2 / 150 T3 / 100 T4 / 100 T5 (see roadmap). Public tasks
live in this repository; the private holdout is not published.

The S0 stage is not declared complete because Colab and Kaggle probes are inaccessible; see
[`../public-docs/testing.md`](../public-docs/testing.md) §3.3.

The internal cognitive evaluation suite, scenario catalogue, contracts, and thresholds are private.
Public evaluation principles are in [`../public-docs/benchmarks.md`](../public-docs/benchmarks.md).
No public task claims private capability coverage.

## Executing tasks

The runner lives in `neko/bench/` and is driven by `python -m neko.bench`:

```bash
python -m neko.bench validate                       # schema and coverage
python -m neko.bench run --submissions benchmarks/submissions/reference.jsonl \
    --run-id local-ref --sandbox docker
python -m neko.bench report --run-dir benchmarks/results/local-ref
```

- `tasks/tasks.jsonl` is the runnable set; `examples/` stays illustrative (`status: draft`).
- Hidden tests live in `tasks/assets/<task-id>/` and are injected only at verification time.
- A task resolves only when acceptance, hidden, and regression signals agree, the unpatched
  repository fails, and no test file was modified. See `public-docs/architecture.md` section 4.
