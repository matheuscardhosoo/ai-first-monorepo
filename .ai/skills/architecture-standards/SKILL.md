---
name: architecture-standards
description: The monorepo's architecture rules — dependency direction, public contracts, no cycles, polyglot toolchains, pure core with injected I/O, typed boundaries, idempotency and the testing hierarchy. Use when designing, writing or reviewing code that adds a package or app, crosses a domain boundary, adds a dependency, or changes a public contract.
---

# Architecture standards

These rules apply to every phase. Domain `AGENTS.md` files can add rules for their domain.

## 1. Topology and dependency rules
```
apps/       deployable apps (APIs, web, workers, CLIs)
packages/   reusable domains, shared libraries, contracts
docs/       epics, specs, plans, ADRs, RCAs, evals, knowledge
.ai/        skills, templates, scripts, MCP config
```
1. **One direction.** `apps/` can import `packages/`. `packages/` never imports `apps/`.
2. **No cycles.** No circular dependency between packages, or between files across packages.
3. **Public contracts only.** Each package exposes one public entry (`index.ts`, `__init__.py`, `api.go`, `lib.rs`). Consumers import only from it. No deep imports.
4. **Declared dependencies.** A package that uses another package declares it (manifest and `depends_on` in its `AGENTS.md` frontmatter).
5. **Every domain has an `AGENTS.md`.** It states responsibility, public API, invariants, and `status: planned` if no code exists yet.

## 2. Polyglot rules
1. Each app or package owns its toolchain (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`).
2. Each app or package works with the root `make lint | type-check | test | build`.
3. A new domain under `apps/` or `packages/` must have a manifest (`pyproject.toml`, `package.json`, `go.mod` or `Cargo.toml`) with test, lint and build commands. Without it, `.ai/scripts/run-domains.sh` skips the domain. Python lint and type-check run only when the domain configures them (`[tool.ruff]`, `[tool.mypy]`).
4. Cross-service or cross-language calls use typed contracts (OpenAPI, Protocol Buffers or JSON Schema) kept in `packages/contracts` or in the spec.

## 3. Design rules
1. **Pure core, imperative shell.** Business logic in `packages/` is deterministic and free of I/O. I/O lives at the edges.
2. **Inject dependencies.** Pass database clients, HTTP clients, clocks and SDKs through constructors or parameters.
3. **Typed boundaries.** No `any`, untyped `dict`, or empty `interface{}` in a public API.
4. **Idempotent async work.** Jobs, webhooks and consumers are idempotent. Retries use exponential backoff with a max.
5. **Fail at the boundary.** Validate input where it enters the system. Return typed errors; do not leak internals.
6. **Simple first.** Add an abstraction only when a second real use exists.

## 4. Testing hierarchy
| Type | Scope | Rule |
|---|---|---|
| Unit | `packages/` | No real I/O (network, DB, file system, clock). |
| Contract | public APIs | Inputs and outputs match the declared schema/types. |
| Integration | `apps/` | Real wiring; test doubles only at the system edge. |
| End-to-end | critical paths | Few; one per critical behavior. |

## 5. Agent guardrails
1. **Verify before use.** Check the manifest before you import a library. Read the signature before you call a function.
2. **Trace every change.** Each new module, function or model traces to a behavior id (`@B-...`), an issue, or a spec section.
3. **Significant decisions get an ADR** in `docs/adr/` (new dependency, data model, public contract, new domain).
