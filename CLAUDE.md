# CLAUDE.md

Canonical guidance lives in AGENTS.md — imported below. Edit AGENTS.md, never this file.

@AGENTS.md

## Claude-only notes
- Skills are auto-discovered from `.claude/skills/` (see AGENTS.md → Skills).
- Domain rules: Claude Code loads nested `AGENTS.md` only when imported; use `make search-context INTENT="..."` or `@packages/<domain>/AGENTS.md` to pull one in.
