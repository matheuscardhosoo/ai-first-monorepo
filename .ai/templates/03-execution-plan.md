---
plan_id: "PLAN-[id]-[01]"
issue: "" # GitHub issue number or URL (the approved unit of work)
epic_id: "" # optional: EPIC-[000]
spec_id: "" # optional: SPEC-[000]
status: "pending" # pending | in_progress | completed | failed | rolled_back
agent_id: "[agent identifier, e.g. claude-sonnet-worker-01]"
created_at: "YYYY-MM-DDTHH:MM:SSZ"
last_checkpoint: "" # UTC ISO time of the last checkpoint; set after every commit (nightly-run)
resume_count: 0 # times a later run resumed this plan; max 3, then NEEDS-HUMAN
fix_attempts: 0 # fix attempts for the current failure; circuit breaker at 2
locked_files:
  - path: "packages/domain/src/index.ts" # a path ending in "/" locks a directory
    mode: "exclusive" # exclusive (shared-read is documentation only: not enforced, check-locks warns)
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

## Checkpoint
<!-- Rewritten after every commit (nightly-run → Checkpoint protocol). A resumed run starts here. -->
- Last finished step:
- Next step:
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- [timestamp] · [skill] · [step] · [what was done / failure + hypothesis] · next: [...]
