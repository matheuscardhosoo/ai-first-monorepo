---
name: tech-debt-audit
description: Read-only audit of one domain for architectural drift, test gaps, untyped boundaries, duplicated code and AI-generated code smells, scored and written to docs/evals, with proposed follow-up issues for human approval. Use for periodic health checks, tech-debt reviews, "how healthy is X", or before planning a refactor.
---

# Tech-debt audit (read-only)

Read `.ai/skills/CONVENTIONS.md` first. Change no code. Propose only.

## Inputs
One domain path (for example `packages/context-router`). One domain per run.

## Checklist
```
- [ ] 1. Baseline
- [ ] 2. Measure
- [ ] 3. Inspect
- [ ] 4. Score
- [ ] 5. Report + proposed issues
```

1. **Baseline.** Read the domain `AGENTS.md`, its specs in `docs/specs/`, related ADRs, and `architecture-standards`.
2. **Measure (commands, not opinions).** Run and record: `make test-domain DOMAIN=<d>`, `make lint`, `make type-check`, `make check-boundaries` (if present), `codegraph cycles` (if `.codegraph/` exists), file count and largest files (`find <d> -type f -name '*.*' | xargs wc -l | sort -n | tail -5`).
3. **Inspect** for these smells, each with file:line evidence:
   - Architectural drift: imports that break the boundary rules; logic in the wrong layer.
   - Test gaps: behaviors or public functions with no test; tests that cannot fail.
   - Untyped boundaries: `any`, untyped dicts, `interface{}` at public APIs.
   - Duplication: the same helper in 2+ places.
   - AI-generated smells: defensive code for impossible states; comments that restate code; unused helpers; invented APIs; hard-coded "metrics" that are constants.
   - Docs drift: the domain `AGENTS.md` claims something the code does not do.
4. **Score** with `.ai/templates/05-tech-debt-eval.md`. Every point lost has a finding.
5. **Report.** Save `docs/evals/EVAL-<date>-<domain-slug>.md` with `status: pending_review`. For the top 3 findings, draft follow-up issues with `write-issue` but **save them as drafts** in the report (do not create them). The human decides.

## Budget
Max 20 file reads. Max 15 findings.
