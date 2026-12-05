# ADR 0005: Template file map and project identity file

## Status
Accepted (2026-12-05, Matheus, with SPEC-004 tech approval). Source: `docs/specs/SPEC-004-template-onboarding-and-sync.md` sections 2.1–2.3, slices S1 and S4.

## Context
EPIC-004 needs 1 rule set that onboarding, updates and 2 checks all use. The template has 252 tracked files. 17 of them mix shared machinery with product content. Today the keep/delete line exists only as a table in the guide. Onboarding must also know the product identity, and updates must know which template release a product runs. The template has no version record.

## Options considered
- **A. A marker comment in each file.** Not possible in JSON or binary files. Every check must open every file. A review cannot see the whole split in 1 place.
- **B. Glob patterns with `**` in YAML.** Needs PyYAML (a new dependency). Python 3.9 `fnmatch` has no `**`. Precedence between globs is hard to read.
- **C. 1 JSON map of exact paths and folder prefixes, longest match wins, plus 1 JSON identity file — selected.** Stdlib only. A tie between groups or an unmatched file fails `make check-template`.

## Decision
1. `.ai/template-sync/files.json` puts every tracked file in exactly 1 group: `shared` (the template owns it; updates change it), `starter` (the product owns it after day 1; updates never change it), `example` (onboarding deletes it), `history` (onboarding deletes it; folder `README.md` files are `shared`).
2. An entry is an exact path or a folder prefix that ends in `/`. The longest matching entry wins.
3. Mixed files are split or marked `starter` (full table: SPEC-004 section 2.2). "Repository facts" move from `.ai/skills/GITHUB.md` to `docs/ops/repository.md` (starter). Eval questions split into `.ai/template-sync/evals-shared.json` (shared) and `packages/agent-evals/datasets-product.json` (starter). The shared `Makefile` includes an optional `Makefile.local` (starter), so products add targets without editing a shared file.
4. `.ai/template-sync/project.json` holds the identity (name, repository, description, issue prefix) and the template origin (repository, version). In the template, `template` is `null`. That value also tells `make check-template` it runs in the template. The product does not store the template identity: the update reads it from `project.json` at each template tag.
5. The release skill bumps `version` in `project.json` in each release changelog PR.
6. The decision records ADR 0001–0006 are `history` (EPIC-004 Q1 (b)). A product starts its own ADR numbers at 0001.

## Consequences
- Positive: 1 file to review for the shared/product split; onboarding and updates cannot disagree; a new file without a group fails the gate.
- Negative: every new template file needs a map entry (1 line). Moving a file between groups is a product-visible change and needs a release note.
- Follow-ups: none.
