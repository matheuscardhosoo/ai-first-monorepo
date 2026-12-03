## Goal
`make lint`, `make type-check`, `make test`, `make build`, `make check-locks` and a new `make check-boundaries` exit **non-zero** when something is wrong, and a single `make verify` runs all of them. CI runs `make verify` and turns red on failure.

## Why (evidence)
Agents trust exit codes. Today every gate reports success no matter what, so an agent "verifies" broken code and moves on — the most expensive failure mode in agentic work (it compounds across later sessions).
- `Makefile` `lint`, `type-check`, `test`, `build`: every per-domain command ends in `2>/dev/null || true` → always exit 0, and errors are hidden.
- `Makefile` `check-locks`: the inline Python ends in `2>/dev/null || echo "Lock check script completed."` → a detected collision (`sys.exit(1)`) is swallowed; if PyYAML is missing, the `ImportError` is swallowed too and the check silently does nothing.
- `.ai/scripts/check-locks.py` (the better, JSON-output validator) is not called by the Makefile. Its no-PyYAML fallback parser cannot read the `locked_files` list (it only reads `key: value` lines), and `except Exception: pass` treats an unparseable plan as "no locks".
- `.ai/scripts/check-boundaries.py` exists but is wired into neither the Makefile nor CI. CI's boundary check is a single `grep "from 'apps/"` (misses Python, `require`, double quotes).
- `.github/workflows/agent-ci-healer.yml` triggers on a workflow named "Build & Test" that does not exist, and its agent step only `echo`es.
- Codegraph house rule (their `AGENTS.md` → "House rules", and `scripts/regression/README.md`): a gate "exits 1 on a regression and prints which project and which check" — and is run before every PR.

## Prerequisite
As of 2026-12-03, `.ai/scripts/check-locks.py`, `.ai/scripts/check-boundaries.py`, `.ai/scripts/base_validator.py` and `packages/common/{__init__,agentic_validator}.py` existed only as **uncommitted** files on the maintainer's machine (plus local edits to `gatekeeper.py` and `INDEX.json`). If `git ls-files .ai/scripts/check-locks.py` prints nothing, STOP and comment on this issue asking the maintainer to push them.

## Context to load
- `Makefile`
- `.ai/scripts/check-locks.py`, `.ai/scripts/check-boundaries.py` (first 60 lines + `execute_validation`), `packages/common/agentic_validator.py` (`run`, `create_parser`)
- `.github/workflows/agent-pr-reviewer.yml`, `.github/workflows/agent-ci-healer.yml`
- `.ai/templates/03-execution-plan.md` (frontmatter shape the lock parser must read)

## Scope
1. **Per-domain runner script.** Create `.ai/scripts/run-domains.sh <lint|type-check|test|build> [DOMAIN]`:
   - Iterates `apps/*` and `packages/*` (or only `DOMAIN` if given), detects the toolchain by manifest exactly like the current Makefile does.
   - A domain with **no manifest** is reported as `SKIP <domain> (no manifest)` — not a failure (several domains currently only contain `AGENTS.md`).
   - A domain whose tool is **not installed** prints `SKIP <domain> (<tool> not installed)`; when env `STRICT=1` this counts as a failure.
   - Any command that exits non-zero → `FAIL <domain>`; keep going, and at the end print a one-line summary `lint: 3 passed, 1 failed, 2 skipped` and exit 1 if any failed.
   - Output is bounded: on failure print only the last 40 lines of that domain's output.
   - For Python `test`: use `python3 -m pytest -q` when pytest is importable, else `python3 -m unittest discover -s tests -q`. Never chain fallbacks with `||` (that hides real failures).
2. **Makefile.** Replace the bodies of `lint`, `type-check`, `test`, `build`, `test-domain` with calls to the script. Replace `check-locks` with `@python3 .ai/scripts/check-locks.py`. Add `check-boundaries: ; @python3 .ai/scripts/check-boundaries.py`. Add `verify: check-locks check-boundaries lint type-check test` (with a `## Run every gate; exits non-zero on any failure` help comment).
3. **Lock parser.** In `check-locks.py`, replace the fallback parser with a small stdlib parser that understands the template's frontmatter: scalar `key: value` lines and a `locked_files:` list whose items are either `- "path"` or `- path: "..."` (with optional `mode`/`acquired_at` sub-keys). Use it always (drop the optional PyYAML branch, so results don't depend on what's installed). An unparseable plan file is a **violation** (`rule: "Plan frontmatter must be parseable"`), not a silent pass.
4. **Tests.** Add `packages/common/tests/test_check_locks.py` (stdlib `unittest`) covering: two `in_progress` plans locking the same path → exit 1; `completed` plan ignored; dict and string list items; malformed frontmatter → exit 1. Use `tempfile.TemporaryDirectory()` + `--root`.
5. **CI.** In `agent-pr-reviewer.yml`, replace the four steps of job `governance-and-quality-check` with `actions/setup-python@v5` (3.11) + `run: make verify`, and delete the `agent-review` job's grep step (now covered by `check-boundaries`). Rename the workflow's `name:` to `Build & Test`.
6. **Healer.** Change `agent-ci-healer.yml` trigger to `workflow_dispatch:` only and add a top comment `# Disabled until a real agent runner is configured (see roadmap).` A healer that can never act should not look active.

## Out of scope
- Adding linters/type-checkers to domains that have none. Changing context-router or agent-evals code.

## Acceptance criteria
- [ ] `make verify; echo "exit=$?"` prints `exit=0` on a clean checkout (skips allowed).
- [ ] Introduce a failing assertion in `packages/context-router/tests/test_engine.py`, run `make test; echo "exit=$?"` → `exit=1` and the output names `packages/context-router`. Revert it.
- [ ] Create two temp plans in `docs/plans/` with `status: in_progress` locking the same file → `make check-locks; echo $?` prints JSON with one violation and `1`. Delete them.
- [ ] `python3 -m unittest discover -s packages/common/tests -v 2>&1 | tail -n 15` → all tests pass.
- [ ] `grep -n "|| true" Makefile` shows matches only inside the `clean` target.
- [ ] `make help` lists `verify` and `check-boundaries`.

## Suggested model tier
mid (Sonnet-class). ~45–60 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-02-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-02-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-02: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
