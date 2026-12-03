---
name: test-validation
description: Rules for writing and checking tests in this repo — derive tests from Gherkin behaviors and acceptance criteria, cover failure paths, keep unit tests isolated and deterministic, and prove each test can fail. Use when writing tests, building a test list, reviewing test coverage, or when a change has no test.
---

# Test validation

Read `.ai/skills/CONVENTIONS.md` first.

## Where tests come from
1. Each locked behavior `@B-<epic>-<n>` → at least 1 test. Put the behavior id in the test name or a comment (for example `test_b003_4_coupon_expired_rejects_payment`).
2. Each acceptance criterion of the issue → a test or a named command.
3. Each failure mode in the spec → a test of the mitigation.

## Levels
| Level | Where | Rule |
|---|---|---|
| Unit | `packages/*` | No real network, database, clock or file system. Inject dependencies and use fakes. Runs in milliseconds. |
| Contract | Public API of a package or service | Validate inputs and outputs against the declared types/schemas. |
| Integration | `apps/*` | Real wiring with test doubles only at the system edge. |
| End-to-end | Critical user path only | Max 1–3 per epic. They are slow; keep them few. |

## Required cases per behavior
- Happy path with concrete values.
- At least 1 failure path: invalid input, missing field, unauthorized, upstream error or timeout — whichever the behavior can meet.
- Boundaries: empty, one, many, max; zero and negative numbers when numbers exist.

## Test quality rules
- Deterministic: fixed seeds, fixed clock, no `sleep`.
- One reason to fail per test. Arrange–Act–Assert layout.
- Assert observable results, not internal calls (unless the call *is* the contract).
- **Prove it can fail:** after green, break the code on purpose (invert a condition or return a wrong value), run the test, and see it fail. Revert. Do this for each new behavior test. Write "mutation-checked" in the plan's test list.
- Do not delete or loosen an existing test to make a change pass. If an old test is wrong, say why in the PR.

## Commands
```bash
make test-domain DOMAIN=<path> 2>&1 | tail -n 40
make test 2>&1 | tail -n 40
```

## Report
List: behaviors covered → test names; behaviors without a test (must be empty, or each has a written reason).
