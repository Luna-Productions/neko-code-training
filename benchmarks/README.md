# NekoBench

Benchmark for Neko Code: repository-scale software engineering and technical investigation.

- Design, metrics, contamination control: [`../docs/06-evaluation.md`](../docs/06-evaluation.md)
- Task schema: [`schema/task.schema.json`](schema/task.schema.json)
- Example tasks: [`examples/tasks.jsonl`](examples/tasks.jsonl) — one T1, one T3, one T5

## Tiers

| Tier | Scope | Primary metric |
|------|-------|----------------|
| T1 | Single unit, complete context | `resolve_rate` |
| T2 | Multi-file, one project | `resolve_rate` |
| T3 | Repo-scale, navigation required | `resolve_rate` + `localisation_f1` |
| T4 | Architectural / cross-language | rubric + build on both sides |
| T5 | Investigation from artefacts | `cause_accuracy` |

## Authoring rules

1. The task must be **solvable**: the reference solution passes and the pre-state fails the target test.
2. Exactly one acceptance signal in `acceptance`, plus an optional `regression` suite.
3. `base_commit` pins the repository; the fix commit never appears in the workspace.
4. No network access at scoring time unless vendored.
5. Declare `difficulty`, `tier`, `languages`, `capabilities`, `license`, and `contamination`.
6. A task whose acceptance is flaky under repeated runs of the reference solution is quarantined, not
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

Seed tasks only: T1, T3 and T5 are present. **T2 and T4 seeds are still missing**, which blocks the S0
exit gate ("at least one runnable task per tier"). Targets are 300 T1 / 250 T2 / 150 T3 / 100 T4 /
100 T5 (see roadmap phase P2).
Public tasks live in this repository; the T3–T5 holdout lives in a private store (decision D13).
