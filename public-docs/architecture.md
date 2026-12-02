# Public repository architecture

## Layout

| Path | Purpose |
|---|---|
| `neko/` | Public benchmark, model-registry, platform, and validation code |
| `datasets/` | Public schemas, examples, and validation tools |
| `benchmarks/` | Public tasks, fixtures, submissions, and result schema |
| `experiments/` | Public run-record schema, registry projection, and validator |
| `platforms/` | Environment probing and capability matrix |
| `tests/` | Public test suite |
| `public-docs/` | Reviewed public documentation |
| `SPECIFICATION.md` | Public normative specification |

## Interfaces

The public interfaces are the JSON schemas, the benchmark CLI, the dataset validator, and the
run-record validator. Internal training code, teacher integration, private corpora, and private
evaluation design are not part of this repository.

## Evidence standard

A claim is cited, measured, or marked `unverified`. An estimate carries its method. A training run
requires a recorded experiment; documentation alone is not evidence of a capability.
