# Public benchmarks

NekoBench is the public benchmark for repository-scale software engineering and investigation.

## Tiers

| Tier | Scope | Primary signal |
|---|---|---|
| T1 | Single function or file | Unit tests |
| T2 | Multi-file change with a known contract | Tests plus regression |
| T3 | Repository investigation and a non-local change | Hidden checks and regression |
| T4 | Architectural or cross-component change | Both-side build and contract tests |
| T5 | Diagnosis or investigation | Cause accuracy and evidence coverage |

## Metrics

Outcome metrics are `resolve_rate`, `regression_rate`, `hidden_pass`, `cause_accuracy`, and
`diagnosis_evidence_coverage`. Process metrics include citation precision, localisation, tool-call
validity, and plan-revision accuracy where the harness records them.

A metric that is not instrumented is reported as planned, not measured.

## Task rules

1. The reference solution passes and the pre-state fails the target check.
2. One acceptance signal plus an optional regression suite.
3. The task pins its source revision and records its licence.
4. Public benchmark tasks are not training data.
5. A task whose acceptance is flaky is quarantined, not counted.
6. Public tasks do not carry internal evaluation identifiers or expected outcomes.

## Commands

```bash
python -m neko.bench validate
python -m neko.bench run --submissions benchmarks/submissions/reference.jsonl \
    --run-id local-ref --sandbox docker
python -m neko.bench report --run-dir benchmarks/results/local-ref
```

`tasks/tasks.jsonl` is the runnable set. `examples/` is illustrative and remains `status: draft`.
Hidden checks live in `tasks/assets/<task-id>/` and are injected only at verification time.
