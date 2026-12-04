---
plan_id: "PLAN-[id]-[01]"
issue: "" # GitHub issue number or URL (the approved unit of work)
epic_id: "" # optional: EPIC-[000]
spec_id: "" # optional: SPEC-[000]
status: "pending" # pending | in_progress | completed | failed | rolled_back
agent_id: "[agent identifier, e.g. claude-sonnet-worker-01]"
created_at: "YYYY-MM-DDTHH:MM:SSZ"
locked_files:
  - path: "packages/domain/src/index.ts"
    mode: "exclusive" # exclusive | shared-read
    acquired_at: "YYYY-MM-DDTHH:MM:SSZ"
---

# Execution plan: [short title]

## 1. Pre-flight
- [ ] Issue has the `ready` label (or epic `product_approved` + spec `tech_approved`).
- [ ] `make check-locks` passes.
- [ ] Dependencies and signatures I will use are verified in the code or manifest.

## 2. Locks
| File | Mode | Why |
|---|---|---|

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|

## 4. Steps
- [ ] **Step 1:** [action] — verify: `[command]`
- [ ] **Step 2:** [action] — verify: `[command]`

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- [timestamp] · [skill] · [step] · [what was done / failure + hypothesis] · next: [...]
