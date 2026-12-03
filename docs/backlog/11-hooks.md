## Goal
The pre-commit hook actually runs, is fast, and only does expensive work when relevant files changed. Claude Code gets two **non-blocking** project hooks that keep generated context fresh and remind agents about locks — without forcing tool choices.

## Why (evidence)
- **The hook is never installed.** `make install-hooks` runs `git config core.hooksPath .ai/scripts`. Git then looks for an executable named `.ai/scripts/pre-commit`, but the script is `.ai/scripts/pre-commit-hook.sh`, so nothing runs. The `cp` fallback only runs if `git config` fails, which it doesn't.
- `pre-commit-hook.sh` runs `git add … .ai/cache/context_index.db`, but `.ai/cache/` and `*.db` are in `.gitignore` (the add silently does nothing — fine, but misleading), and runs the retrieval eval gate on **every** commit even when no context file changed.
- Codegraph tested hooks carefully (`docs/design/agent-codegraph-adoption.md`): a PreToolUse hook that **denies** `Read` and redirects to their tool was A/B-tested and **rejected** — "~2× tool calls, more turns … the agent fought the deny" and routed around it via `Bash`. Their conclusion: forcing is the wrong lever; hooks are fine for *freshness* and *soft context*, not for blocking normal tools.

## Context to load
- `Makefile` (`install-hooks`), `.ai/scripts/pre-commit-hook.sh`, `.gitignore`
- `.ai/scripts/check-locks.py` (how plans/locks are read)
- Claude Code hooks reference: https://docs.claude.com/en/docs/claude-code/hooks (check the exact JSON fields for `PostToolUse` `additionalContext` before writing the script)

## Scope
1. **Git hook.** `git mv .ai/scripts/pre-commit-hook.sh .githooks/pre-commit` (create `.githooks/`, keep it executable). `install-hooks` → `git config core.hooksPath .githooks`.
2. **Make it cheap.** In the hook: always run `make -s check-locks`; run `make -s check-agent-docs check-context-budget` if those targets exist; run the re-index + `git add INDEX.json MAP.md` only when staged files include an `AGENTS.md`; run `make -s eval-gate` only when staged files touch `packages/context-router/`, `packages/agent-evals/` or any `AGENTS.md`. Remove the `.db` from `git add`. Print one line per step; on failure print the last 30 lines and exit 1. Target: < 2 s when no context file is staged.
3. **Claude Code hooks** in `.claude/settings.json` (create; project scope, committed):
   - `PostToolUse`, matcher `Edit|Write|MultiEdit` → `.claude/hooks/after-edit.sh`:
     - Reads the hook JSON from stdin (`tool_input.file_path`).
     - If the path ends with `AGENTS.md` → run `make -s index-context >/dev/null 2>&1` (keeps `INDEX.json`/`MAP.md` in sync).
     - If the path is under `apps/` or `packages/` and is **not** listed in `locked_files` of any `docs/plans/*.md` with `status: in_progress` → emit `additionalContext`: "`<path>` is not in any in_progress plan's locked_files. Add it to your plan and run `make check-locks`." Never block.
     - Must finish in < 500 ms and exit 0 on any internal error (a broken hook must not break the session).
   - **Do not** add any hook that denies `Read`, `Grep` or `Bash` (see evidence above). Add that sentence as a comment in the script.
4. A tiny test: `packages/common/tests/test_after_edit_hook.py` feeds sample JSON on stdin to the script (via `subprocess`) for: an AGENTS.md edit, a locked file, an unlocked file, malformed input → exit 0 in all cases and the reminder only for the unlocked file.
5. AGENTS.md "Commands": `make install-hooks` — "run once after cloning".

## Out of scope
- SessionStart hooks (search already syncs on every call — measure before adding more).

## Acceptance criteria
- [ ] `make install-hooks && git config core.hooksPath` → `.githooks`.
- [ ] Stage a one-line change to `docs/knowledge/lessons-learned.md` and `git commit` → hook output shows `check-locks` and finishes in < 2 s (`time git commit …`).
- [ ] Stage two conflicting `in_progress` plans → `git commit` is rejected. Clean up.
- [ ] `echo '{"tool_name":"Edit","tool_input":{"file_path":"packages/context-router/context_router/engine.py"}}' | .claude/hooks/after-edit.sh; echo $?` → prints the reminder (no plan locks that file) and `0`.
- [ ] `echo 'not json' | .claude/hooks/after-edit.sh; echo $?` → `0`.
- [ ] `python3 -m json.tool .claude/settings.json >/dev/null` and `make verify` → 0.

## Suggested model tier
small (Haiku/Flash-class). ~30 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-11-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-11-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-11: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
