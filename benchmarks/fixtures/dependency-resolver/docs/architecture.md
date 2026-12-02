# Architecture

- `src/model.py` defines a package and its required and optional dependencies.
- `src/registry.py` turns package records into a name-to-dependencies graph.
- `src/resolver.py` returns a dependency-first install order.

Contract:

1. Every dependency appears before the package that needs it.
2. Roots and dependency lists are ordered lexicographically so the result does
   not depend on manifest insertion order.
3. A cycle raises `DependencyCycle` and records the cycle path.
4. Optional dependencies are included only when explicitly enabled.
