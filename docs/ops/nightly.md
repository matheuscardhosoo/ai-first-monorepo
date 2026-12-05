# Nightly run — scheduled-task settings

The nightly run implements and reviews open `ready` issues while no human is around. All the process lives in the repo skill `.ai/skills/nightly-run/SKILL.md`. The scheduled task only points to it. Spec: `docs/specs/SPEC-003-nightly-implement-review-loop.md` (sections 2.1, 2.4, slice S5). Behavior @B-003-1.

## Settings

| Setting | Value | Notes |
|---|---|---|
| Schedule (cron) | `45 6 * * *` | UTC. |
| Timezone | America/Sao_Paulo | 03:45 local time, after the usage window renews. |
| Mode | `cloud` | A cloud scheduled task. GraphQL `gh` calls are blocked there: use REST (`.ai/skills/GITHUB.md` → "Cloud sandbox (REST only)"). |
| Implementer model | `claude-sonnet-5-5` | The floor. No sub-agent of the nightly run uses a smaller model. |
| Reviewer model | `claude-opus-5-5` | Stronger than the implementer (`review-loop` step 3). Never below Sonnet. |
| Environment | The repo's default cloud environment | Needs `gh` authenticated for this repository and push access to `origin`. |
| Cap | 6 issues per run | Set by `make nightly-queue`. |

Change a model or the schedule here first, then in the scheduled task, in the same session.

## Scheduled-task instruction

Paste this block as the whole instruction of the scheduled task. Nothing else goes there.

```
Unattended nightly run for matheuscardhosoo/ai-first-monorepo. No human is available.
Read AGENTS.md, then run the skill `nightly-run` with mode=cloud.
Every sub-agent runs on Sonnet or a stronger model. Never a smaller one.
```

`packages/common/tests/test_nightly_ops_doc.py` checks this block: max 120 words, it names `nightly-run` and `mode=cloud`, and it forbids models below Sonnet.

## Replace the old instruction (human only)

The scheduled task in use before SPEC-003 holds the whole process (about 1,000 words). After the PR that adds this file merges:

1. Open the scheduled task in Claude Code (claude.ai → Code → Routines, or `/schedule` in a session).
2. Check the schedule, model and environment against the table above.
3. Replace the whole instruction with the block above. Do not keep parts of the old text: the checkpoint protocol, the REST rules and the "no human" rules now live in `nightly-run`, `GITHUB.md` and the plan template.
4. Run it once by hand and read the morning report in the run output.

An agent never edits the scheduled task by itself. It may do it in a session only when the human asks.
