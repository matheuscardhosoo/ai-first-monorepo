## Goal
`make eval` reports only things it actually measured, on a dataset hard enough to fail, and `make eval-gate` compares every intent against a committed golden file so a ranking regression is caught even when the average stays above 90%.

## Why (evidence)
- `packages/agent-evals/agent_evals/metrics.py`: `hours_saved_per_sprint` is `200 tasks × 2 min / 60` — a **constant 6.67 h** no matter what the benchmark measures. `dollars_saved_per_1k_queries` assumes $3/M input tokens. Both are printed in `docs/evals/EVAL-2026-11-06.md` as KPIs ("~6.7 hours / sprint", "$8.29 / 1k queries") next to measured values.
- The "Naive Raw Traversal" arm (`raw_traversal.py`) is a simulation of an agent, not an agent; its "~40% top-1" is a property of the simulator.
- `datasets.py` has 8 intents — one per domain, each phrased with that domain's own keywords — so 100% top-1 is close to guaranteed and can't detect regressions.
- A single average threshold hides per-intent regressions. Codegraph's regression gate (`scripts/regression/README.md`) compares every case against `expected.json` "the results of the last build that was accepted", and its house rule: *update `expected.json` only when the new result is the one wanted and the PR says why, never to make a failure go away.* Their reason: two regressions shipped while all tests passed, because "each was validated on the inputs its author thought of".

## Context to load
- `packages/agent-evals/agent_evals/metrics.py`, `datasets.py`, `gatekeeper.py`, `runner.py`, `benchmark.py`
- `packages/agent-evals/tests/test_evals.py`
- `docs/evals/EVAL-2026-11-06.md`
- `MAP.md` (domain list)

## Scope
1. **Remove assumption-based KPIs.** Delete `dollars_saved_per_1k_queries` and `hours_saved_per_sprint` from `EvalSummary`, the runner output and the README. If cost is wanted, print `input tokens saved per query` only (measured). Rename the baseline everywhere to **"simulated raw traversal"**.
2. **Dataset ≥ 32 intents** in `datasets.py` (keep the 8 existing IDs unchanged):
   - 8 **paraphrases** that avoid the domain's own keywords (e.g. "where do we check a user's JWT?" → `packages/auth`).
   - 8 **cross-domain** intents with 2 acceptable domains (e.g. "API returns 500 when the DB pool is exhausted" → `apps/api-gateway` or `packages/database`).
   - 4 **governance** intents that must route to `root` (locks, gates, model tiers, anti-flailing).
   - 4 **negative** intents with `expected_domain = None` (e.g. "configure Kubernetes ingress TLS") — correct when the top result's score is below a `NO_MATCH_SCORE` threshold you add to the engine result as `best_score`; report it as `no-match accuracy`.
3. **Metrics.** Add top-3 accuracy and MRR alongside top-1. Report per-category accuracy.
4. **Golden file.** `packages/agent-evals/expected.json`: for each intent ID, the accepted top-1 domain and rank of the expected domain. `make eval-gate` fails (exit 1, JSON violation naming the intent ID, expected vs got) when any intent's expected-domain rank gets **worse** than in `expected.json`, in addition to the existing overall threshold. `make eval-accept` rewrites `expected.json` from the current results and prints a reminder: "Commit with a PR note explaining why the new ranking is better."
5. **Stability.** Run the gate twice and assert identical output (the engine claims deterministic ranking — test it).
6. **Docs.** Add a "Status: superseded" note at the top of `docs/evals/EVAL-2026-11-06.md` pointing to the new report; regenerate the report as `docs/evals/EVAL-<today>.md` with the new metrics, and state the dataset size and the simulated nature of the baseline in its first paragraph.
7. **Tests.** Update `test_evals.py`: removed fields; negative-intent scoring; golden-file regression detection (fixture with a worse rank → violation).

## Out of scope
- Real agent runs (AIF-10). Tuning ranking weights — if new intents fail, **record** the failures (they are the point) and set the overall threshold to the measured value rounded down to the nearest 5%; note it in the PR as a follow-up.

## Acceptance criteria
- [ ] `grep -rln "hours_saved\|dollars_saved\|Sprint Hours\|Dollar Savings" packages/ docs/evals/` → only `docs/evals/EVAL-2026-11-06.md` (the superseded report).
- [ ] `python3 -c "import sys;sys.path.insert(0,'packages/agent-evals');from agent_evals.datasets import BENCHMARK_INTENTS as B;print(len(B))"` → ≥ 32.
- [ ] `make eval 2>&1 | tail -n 25` shows top-1, top-3, MRR, no-match accuracy and per-category rows.
- [ ] Edit `expected.json` to claim a better rank for one intent → `make eval-gate; echo $?` → `1` naming that intent. Revert.
- [ ] `make eval-gate > /tmp/a.json; make eval-gate > /tmp/b.json; diff <(grep -v duration /tmp/a.json) <(grep -v duration /tmp/b.json)` → no diff.
- [ ] `make test-domain DOMAIN=packages/agent-evals 2>&1 | tail -n 5` and `make verify` → pass.

## Suggested model tier
mid (Sonnet-class) to implement; a human should review the new intents. ~60 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-09-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-09-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-09: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
