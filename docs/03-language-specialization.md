# 03 — Language Specialisation

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §6.

## 1. Scope

**Primary — advanced training (depth over breadth).** Rust, C++, C#, Python, TypeScript, Java.
**Complementary — working proficiency.** C, JavaScript, Go, PHP, Ruby, Lua, SQL, Bash, PowerShell.
**Additional technologies.** Assembly (x86-64, ARM64), CMake, GLSL, HLSL, WGSL.
**Frontend ecosystems.** Angular and React — frameworks and development ecosystems.
**Out of scope for the current programme.** Kotlin, Swift, Dart.

"Advanced" means the model is trained on *mechanism*, not API recall: how the type system, memory
model, concurrency model, runtime, and build system actually behave, and how they fail.

## 2. Per-language training contract

Each primary language has the same seven-part contract. The toolchain column is the verification
signal used by P3 and by the RL reward in S4.

### Rust

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Ownership, borrowing, lifetimes, traits, generics, variance, `Pin` | Fighting the borrow checker by cloning; `unsafe` used to silence lifetimes |
| Memory | Stack/heap, `Drop`, arenas, `Rc`/`Arc`, leaks via cycles | `Arc<Mutex<>>` held across `.await`; self-referential structs |
| Concurrency | `Send`/`Sync`, channels, `tokio`, lock ordering, cancellation | Deadlock on nested locks; lost wakeups; blocking in async context |
| Runtime / build | Cargo workspaces, features, `build.rs`, cross-compilation | Feature unification surprises; missing `#[cfg]` guards |
| Stdlib / ecosystem | `std` collections, `Result` ergonomics, `serde`, `rayon` | Overusing `unwrap`; `?` on incompatible error types |
| Performance | Zero-cost abstractions, monomorphisation, allocation profiling | Accidental `Vec` copies; `collect` in hot loops |
| Verification | `cargo build`, `cargo test`, `clippy -D warnings`, `cargo fmt --check`, optional `miri`, `cargo bench` | — |

### C++

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Value categories, templates, concepts, ADL, overload resolution | Slicing; dangling references from temporaries |
| Memory | RAII, smart pointers, allocators, move semantics, alignment | Double free; use-after-move; `shared_ptr` cycles |
| Concurrency | `std::thread`, atomics, memory ordering, `std::async` | Data races; `memory_order_relaxed` misuse; false sharing |
| Runtime / build | CMake targets, translation units, ODR, link order, ABI | ODR violations; header-only bloat; ABI breaks across compilers |
| Stdlib | STL containers/algorithms, ranges, `string_view` | Iterator invalidation; `string_view` outliving its buffer |
| Performance | Cache behaviour, inlining, PGO, `-O2`/LTO | Premature virtualisation; hidden allocations in copy paths |
| Verification | `cmake --build`, `ctest`, sanitizers (`asan`/`ubsan`/`tsan`), `clang-tidy` | — |

### C#

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Value vs reference types, generics, nullable reference types, records, pattern matching | Boxing in hot paths; nullability suppressions |
| Memory | GC generations, `IDisposable`, `Span<T>`, `ArrayPool` | Event-handler leaks; `async void` |
| Concurrency | `Task`, `async`/`await`, `SynchronizationContext`, `Channel<T>` | `.Result` deadlocks; fire-and-forget tasks |
| Runtime / build | .NET project files, target frameworks, trimming/AOT, NuGet | Multi-targeting errors; transitive package conflicts |
| Stdlib | LINQ (cost awareness), `System.Text.Json`, DI container | Multiple enumeration of `IEnumerable`; LINQ in hot loops |
| Architecture | Layering, DI lifetimes, options pattern, hosted services | Captive dependencies (singleton holding scoped) |
| Verification | `dotnet build`, `dotnet test`, analyzers, `dotnet format --verify-no-changes` | — |

C# is also the training route for .NET-based Android-adjacent work (Xamarin/.NET MAUI class libraries,
bindings). Native Android development in Kotlin/Java is out of scope except for Java interop surfaces.

### Python

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Duck typing, protocols, dataclasses, type hints, `mypy` strictness | Mutable default arguments; shadowing builtins |
| Memory | Reference counting, cycles, `__slots__`, generators | Retaining large frames via closures; unbounded caches |
| Concurrency | GIL, `asyncio`, threads vs processes, `concurrent.futures` | Blocking calls in the event loop; shared mutable state across tasks |
| Runtime / build | Packaging (`pyproject.toml`), virtualenvs, wheels, entry points | Unpinned transitive dependencies; import-time side effects |
| Stdlib | `collections`, `itertools`, `pathlib`, `contextlib`, `typing` | Reinventing stdlib; regex over-parsing |
| Tooling / AI | NumPy/PyTorch idioms, vectorisation, data pipelines | Python loops over tensors; silent dtype promotion |
| Verification | `pytest`, `mypy`, `ruff`, `python -m compileall`, coverage | — |

### TypeScript

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Structural typing, narrowing, generics, conditional/mapped types, `satisfies` | `any` escape hatches; unsound casts at boundaries |
| Runtime | Node event loop, ESM vs CJS, module resolution, bundling | Dual-package hazards; top-level await in CJS |
| Async | Promises, `async`/`await`, cancellation, streams | Unhandled rejections; `forEach` with async callbacks |
| Build | `tsconfig` project references, monorepo tooling, bundlers | Path-alias drift; type-check vs emit mismatch |
| Frontend | React and Angular ecosystems (see §5) | Stale closures; effect dependency errors |
| Verification | `tsc --noEmit`, `eslint`, `vitest`/`jest`, `npm run build` | — |

### Java

| Aspect | Training content | Failure modes to teach |
|--------|------------------|------------------------|
| Semantics / types | Generics erasure, interfaces, records, sealed types, annotations | Raw types; reflection overuse |
| Memory | JVM heap, GC choices, object headers, `WeakReference` | Retaining through static maps; large object churn |
| Concurrency | `java.util.concurrent`, `CompletableFuture`, virtual threads, happens-before | Deadlocks; publishing partially constructed objects |
| Runtime / build | Maven/Gradle, BOMs, JPMS modules, classpath conflicts | Diamond dependency conflicts; scope errors |
| Enterprise | Spring Boot structure, transactions, JPA, layering | N+1 queries; transaction boundary mistakes |
| Verification | `mvn -q verify` / `gradle build test`, static analysis | — |

## 3. Complementary languages

Trained to *read and modify competently*, not to expert depth. Each still needs its verification
signal, because correctness claims must be checkable.

| Language | Typical role in tasks | Verification |
|----------|----------------------|--------------|
| C | ABI surface, embedded, interop substrate | `gcc`/`clang` + sanitizers |
| JavaScript | Legacy and untyped frontend/Node code | `node --check`, `eslint`, tests |
| Go | Services, tooling, concurrency | `go build`, `go test -race`, `go vet` |
| PHP | Web backends, Composer ecosystems | `php -l`, `phpunit`, static analysis |
| Ruby | Rails and scripting | `ruby -c`, `rspec`, `rubocop` |
| Lua | Embedded scripting, game engines | `luac -p`, `busted` |
| SQL | Schema and query work | Migrations + query execution against a test database |
| Bash | Build/CI automation | `shellcheck`, `bash -n`, dry runs |
| PowerShell | Windows automation | `Invoke-ScriptAnalyzer`, `-WhatIf` dry runs |

## 4. Additional technologies

| Technology | What is trained | Verification |
|------------|-----------------|--------------|
| Assembly (x86-64, ARM64) | Calling conventions, register allocation, stack frames, SIMD basics, reading compiler output | Assemble + execute; ABI conformance tests |
| CMake | Targets, transitive usage requirements, generators, toolchain files | `cmake --build` + `ctest` |
| GLSL / HLSL / WGSL | Shader stages, data layout, precision, portability across APIs | Compile with the target compiler; render/validation harness where available |

Assembly is taught primarily as a **reading and debugging** skill: the model must be able to explain
what the compiler emitted and why a low-level fault occurs. Writing large assembly is not a goal.

## 5. Frontend ecosystems (frameworks, not languages)

Angular and React are studied as **frameworks and development ecosystems**, which is a different
training shape from a language:

- **Framework model:** rendering and reconciliation, component lifecycle, state ownership, data flow.
- **Ecosystem:** routing, data fetching, forms, build tooling, testing utilities, package conventions.
- **Versioning:** framework major-version migrations are a distinct, high-value task family, because
  they involve mechanical change at scale plus judgement about deprecated patterns.
- **Verification:** component tests, type checks, and production builds; end-to-end tests where the
  environment permits.

They are **never** described as programming languages, and their records are tagged with
`languages: ["typescript" | "javascript"]` plus `frameworks: ["react" | "angular"]`.

## 6. Interoperability matrix

Interop is a first-class capability (F10), not an afterthought. Each pair below gets boundary tasks
with builds on both sides.

| Boundary | Mechanism | What must be taught |
|----------|-----------|---------------------|
| Rust ↔ C | `extern "C"`, `bindgen`, `cxx` | ABI layout, ownership transfer, panics across FFI |
| C++ ↔ C | `extern "C"` shims | Name mangling, exception boundaries, allocation ownership |
| C# ↔ native | `P/Invoke`, `LibraryImport`, `Marshal` | Marshalling, calling convention, string lifetime |
| Python ↔ native | C extension API, PyO3, Cython, `ctypes` | GIL handling, reference counting, buffer protocol |
| Python ↔ C# | `pythonnet` | Runtime initialisation, threading models |
| Java ↔ native | JNI, Panama/FFM API | Local vs global refs, exception translation |
| TypeScript/JS ↔ native | N-API, WASM | Memory model, async bridging, ABI stability |
| Go ↔ C | cgo | Pointer rules, goroutine/thread interaction |

## 7. Language coverage in the data pipeline

- Every record declares `languages[]` from a closed enum; the validator rejects unknown values.
- Dataset manifests report a language histogram so imbalance is visible before training, not after.
- Tokenizer efficiency per language is a measured input to D14 (vocabulary extension). Measure
  tokens-per-line on a fixed sample of each primary language before deciding.

## 8. Exclusions and why

Kotlin, Swift, and Dart are excluded from the current scope. They are not judged unimportant; they
are excluded because spreading the corpus thinner would reduce depth in the six primary languages
without producing a verifiable capability. Adding one later requires: toolchain verification support,
a task-archetype list, and benchmark coverage — the same contract as the primaries.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter. |
