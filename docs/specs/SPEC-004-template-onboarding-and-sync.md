---
spec_id: "SPEC-004"
epic_id: "EPIC-004"
title: "Onboard new repositories from the template and keep them up to date"
status: "tech_approved" # draft | tech_grilling | tech_approved | implemented
target_paths: [".ai/template-sync", ".ai/scripts", ".ai/skills/release", ".ai/skills/GITHUB.md", "packages/agent-evals", "packages/common/tests", "docs/guide", "docs/ops", "Makefile", "README.md", "CHANGELOG.md"]
adrs: ["docs/adr/0005-template-file-map-and-project-identity.md", "docs/adr/0006-template-update-by-per-file-three-way-merge.md"]
tech_approved_by: "Matheus" # set by a human only
tech_approved_at: "2026-12-05" # set by a human only
---

# Spec: Onboard new repositories from the template and keep them up to date

> Approved by Matheus on 2026-12-05 (in chat).

> Every component traces to a locked behavior id (`@B-004-n`) in [EPIC-004](../epics/EPIC-004-template-onboarding-and-sync.md). Delete any component that does not.

## 1. Context, goals, non-goals
- **Context:** See EPIC-004. A new product repository needs a 1-hour manual clean-up today, and it never gets template fixes after that. Shape A was chosen: 1 file map drives onboarding, updates and 2 new checks. This spec designs those parts and cuts them into 6 slices inside the 2 epic slices and their cut line (epic 2.1).
- **Goals (behaviors covered):** @B-004-1 … @B-004-20.
- **Non-goals (epic no-gos):** automatic merge or auto-merge of a proposal; a scheduled update; a per-file opt-out list; changes sent back to the template; template history, example domains, issues or pull requests in a product repository; changes on the code host during onboarding; migration of product content when the template moves a folder; a graphical wizard.
- **Non-goals (technical):** rename detection (a rename is "delete + add"); automatic conflict resolution; detection of the starting version for repositories created before this epic (a guide step); a check that a release tag was moved after onboarding (tags are pushed by humans only); a new runtime dependency (stdlib Python 3.9 and `git` only, plus `gh` for the proposal and the release check).

## 2. Design

### 2.1 Placement
Everything lives in the repository machinery: `.ai/template-sync/` (data), `.ai/scripts/` (scripts), the Makefile, skills and the guide. No new domain in `apps/` or `packages/`. Scripts follow the existing pattern: a stdlib script per command, a Makefile target, tests in `packages/common/tests/`. The pure logic sits in 1 module without I/O (`template_sync.py`). The command scripts are thin shells around it (architecture-standards 3.1).

| New or changed | Purpose | Behaviors |
|---|---|---|
| `.ai/template-sync/files.json` (new) | The file map: each tracked file is `shared`, `starter`, `example` or `history`. | 1, 4, 11, 13 |
| `.ai/template-sync/project.json` (new) | The project identity. In the template, `template` is `null` and `version` is the latest published release. After onboarding, `template` records the template repository and version. | 6, 9, 11, 12 |
| `.ai/template-sync/evals-shared.json` (new) | The starting eval questions for the shared packages (min 2 per package). Shared group. | 8 |
| `.ai/scripts/template_sync.py` (new) | Pure core: map resolution, history-id search, identity rewrite, onboarding plan, update plan per file, target release choice, release-notes parse, proposal body, release readiness. | 1–8, 11–19 |
| `.ai/scripts/check-template.py` → `make check-template` (new, in `verify`) | In the template only: every file in exactly 1 group, no history id in a shared or kept starter file, min 2 shared eval questions per shared package. In a product repository it prints `SKIP` (the Makefile and `verify` are shared, so the target exists there too). | 1, 3, 8 |
| `.ai/scripts/release-check.py` → `make release-check` (new, not in `verify`) | Release precondition: every workflow run for the current `origin/master` HEAD commit is `success`, and `make check-template` passes. | 2 |
| `.ai/scripts/onboard.py` → `make onboard` (new) | Guards, preview, delete, rewrite, record, rebuild index and baseline, run `make verify`, print human-only host steps. | 4–10 |
| `.ai/scripts/template-update.py` → `make template-update` (new) | Fetch release tags, choose the target, plan and apply per file, commit to branch `template/update`, open or refresh 1 pull request. | 11–20 |
| `.ai/scripts/check-pr-body.py` (changed) | Accept `Template release: v<semver>` as the first line instead of `Closes #<n>`, only when called with `--branch template/update`. | 19 |
| `.ai/skills/release/SKILL.md` (changed) | Run `make release-check` first; bump `project.json` `version` in the changelog PR; write the `### Needs manual change` subsection. | 2, 15 |
| `.ai/skills/GITHUB.md` (changed) + `docs/ops/repository.md` (new) | Split: "Repository facts" move to the starter file `docs/ops/repository.md`, so `GITHUB.md` is shared only. | 1, 13 |
| `packages/agent-evals/agent_evals/datasets.py` (changed) | Read shared questions from `evals-shared.json` and product questions from `packages/agent-evals/datasets-product.json` (starter). | 8 |
| `Makefile` (changed) | Add `-include Makefile.local` at the end, so products add targets without editing the shared Makefile. | 13, 14 |
| `docs/guide/new-project.md` (rewritten), `docs/guide/reference.md` (changed) | Short flow: template button → `make onboard` → host steps; "Take template releases"; manual version record for old repositories. | 5, 6, 11 |
| Shared files that cite history ids (changed) | Replace each history id with a placeholder (`<PREFIX>-NN`) or remove the citation. The exact list is the output of `make check-template` in S2. | 3 |

### 2.2 Classification of the mixed and product-owned files
The epic counts 17 mixed or product-owned files (epic 1.2). Each gets exactly 1 owner. Products extend shared files only through named extension points.

| File | Group | Reason / extension point |
|---|---|---|
| `AGENTS.md` | starter | The product describes itself here. Template changes reach it only as "Needs manual change" (@B-004-15). |
| `CLAUDE.md`, `GEMINI.md`, `.cursor/rules` | shared | Thin wrappers of `AGENTS.md` (`make check-agent-docs`). |
| `README.md`, `docs/index.md`, `docs/_config.yml` | starter | Product identity. Onboarding rewrites them once. |
| `CHANGELOG.md`, `MAP.md`, `INDEX.json`, `packages/agent-evals/expected.json` | starter, reset on onboard | Onboarding writes a fresh start state. |
| `.ai/skills/GITHUB.md` | shared (after the split) | Repository facts move to `docs/ops/repository.md` (starter). |
| `.ai/mcp/servers.json`, `.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json` | starter | Products add their own servers. The 3 generated configs follow `servers.json`. |
| `docs/ops/nightly.md` | starter | Holds the product repository and schedule. |
| `docs/knowledge/lessons-learned.md` | starter | Products grow their own lessons. Onboarding keeps the template lessons. |
| `docs/guide/status.md` | starter | Lists the repository's own epics and plans. |
| `packages/agent-evals/agent_evals/datasets.py` | shared (after the split) | Questions move to `evals-shared.json` (shared) and `datasets-product.json` (starter). |
| `.github/pull_request_template.md` | shared | A copy of `.ai/templates/06-pull-request.md` (`make check-pr-template-sync`). |
| `Makefile` | shared | Extension point: `Makefile.local` (starter, absent in the template). Domains need no Makefile edit: `run-domains.sh` finds them by manifest. |
| `.gitignore` | starter | Products add their own ignores. |
| `.github/workflows/*` | shared | Products add their own workflow files. CI runs `make verify` only (CONVENTIONS → Gates). |

### 2.3 Public contracts

**File map** (`.ai/template-sync/files.json`):
```python
Group = Literal["shared", "starter", "example", "history"]

class FileMap(TypedDict):
    schema: Literal[1]
    # Each entry is an exact path or a folder prefix that ends in "/".
    # The longest matching entry wins. A tie between groups, or no match, is an error.
    groups: Dict[Group, List[str]]
    # Starter files that onboarding resets to a fixed start state instead of keeping.
    reset_on_onboard: List[str]
```
Example entries: `"docs/plans/"` is `history`, `"docs/plans/README.md"` is `shared`, `"packages/auth/"` is `example`, `"AGENTS.md"` is `starter`.

**Project identity** (`.ai/template-sync/project.json`):
```python
class Identity(TypedDict):
    name: str            # ^[a-z0-9][a-z0-9-]{1,99}$
    repository: str      # "<owner>/<name>", owner ^[A-Za-z0-9][A-Za-z0-9-]{0,38}$
    description: str     # 1 line, max 200 chars, no backtick
    issue_prefix: str    # ^[A-Z][A-Z0-9]{1,9}$

class TemplateOrigin(TypedDict):
    repository: str      # template "<owner>/<name>"
    version: str         # "v<major>.<minor>.<patch>"

class Project(TypedDict):
    schema: Literal[1]
    identity: Identity
    version: str                       # template only: the latest release, bumped by the release skill
    template: Optional[TemplateOrigin] # None in the template; set once by onboarding
```
The template identity is not copied into the product. The update reads it from `project.json` at each template tag.

**Identity rewrite.** A literal replace with fixed needles, applied to text files only:

| Needle (template value) | Context rule | Where |
|---|---|---|
| `<owner>/<name>` of the template | Only inside `github.com/<owner>/<name>` followed by `.git`, `/issues`, `/pulls`, `/actions`, `/blob/master`, `/tree/master` or end of URL; and the `repository:` value in `docs/_config.yml`. Never inside `/blob/v<semver>/` or `/tree/v<semver>/` (links pinned to a template release). | shared + starter |
| `<owner>.github.io/<name>` and `baseurl: "/<name>"` | Exact string. | starter |
| `<PREFIX>-` (issue prefix) | Only when followed by `NN` or digits, and not preceded by a letter or digit. | shared + starter |
| template name and description | Exact string. | starter, onboarding only |

`make check-template` fails when a shared file holds the template prefix in another form, so the rewrite never misses one. The update builds 2 rewrite pairs: base identity (from `project.json` at the recorded tag) → product, and target identity (from `project.json` at the target tag) → product. A template rename between releases is so rewritten too.

**Update plan** (pure output of `plan_file`, 1 per shared path of the target map):
```python
Action = Literal["skip", "add", "replace", "merge", "delete", "conflict", "kept_deleted"]

@dataclass(frozen=True)
class FilePlan:
    path: str
    action: Action
    content: Optional[bytes]  # bytes to write for add/replace/merge/conflict-with-markers; None otherwise
    mode: Optional[int]       # 0o100644 or 0o100755 of the target; applied on add/replace/merge
    reason: str               # 1 line for the proposal

def plan_file(path: str, base: Optional[Blob], new: Optional[Blob], local: Optional[Blob]) -> FilePlan: ...
```
`plan_file` is total. Rows are checked top to bottom; the first match wins. "≠" compares bytes after the rewrite.

| # | base | new | local | Action |
|---|---|---|---|---|
| 1 | none | none | any | not called (path not in base or target) |
| 2 | = new | = base | any | skip |
| 3 | none | present | none | add |
| 4 | none | present | = new | skip |
| 5 | none | present | ≠ new | conflict, keep local, no markers |
| 6 | present | none | none | skip |
| 7 | present | none | = base | delete (@B-004-17) |
| 8 | present | none | ≠ base | conflict, keep local, no markers (@B-004-16) |
| 9 | present | present | none | kept_deleted: the owner deleted it; the file stays deleted and is listed under "Kept deleted" |
| 10 | present | present | = base | replace |
| 11 | present | present | ≠ base, text | `git merge-file`: exit 0 → merge; exit 1–127 → conflict with markers `local` / `<target>` (@B-004-14, @B-004-16); exit > 127 → abort the run, no branch change |
| 12 | present | present | ≠ base, binary or symlink | conflict, keep local, no markers |

A blob is binary when its first 8 KiB hold a NUL byte. The test covers all 12 rows, the exec bit and a CRLF file.

**Map changes between releases.** The update uses the target tag's map only. A path that is shared in the target map gets `plan_file`. A path that is not shared in the target map is never touched. 2 cases go to "Needs manual change": a path that was shared at base and is starter at the target, and a path that is new and starter at the target.

**Update report** (input of the proposal body):
```python
class UpdateReport(TypedDict):
    from_version: str
    to_version: str
    conflicts: List[FilePlan]       # listed first in the body
    needs_manual_change: List[str]  # "<path>: <instruction>" from release notes + the 2 map cases above
    kept_deleted: List[str]
    changed: List[FilePlan]         # add / replace / merge / delete
    release_notes: List[Tuple[str, str]]  # (version, CHANGELOG section) for each version in (from, to]
```

**Release notes contract.** The template `CHANGELOG.md` section of each release can hold:
```markdown
### Needs manual change
- `AGENTS.md`: Mention `make template-update` under Commands.
```
The update reads these sections from the template `CHANGELOG.md` at the target tag. It lists the lines and never applies them (@B-004-15).

**Commands:**
```bash
make check-template                                   # in verify; SKIP outside the template
make release-check                                    # needs gh; not in verify
make onboard NAME=invoice-hub OWNER=acme DESCRIPTION="..." PREFIX=INV [PREVIEW=1]
make template-update [DRY_RUN=1]                      # needs gh for the pull request
```
`make onboard` asks only for missing values, and only on a terminal. Without a terminal, a missing value stops it (@B-004-7, @B-004-8). `DRY_RUN=1` prints the report and changes nothing.

**Proposal pull request:** branch `template/update`; title `chore(template): update to <to_version>`; body first line `Template release: <to_version>`, then the sections of `.ai/templates/06-pull-request.md`. "What changed" lists "Conflicts", "Needs manual change" and "Kept deleted" first. "Behaviors covered" says `N/A — template release`. The tool's commit has the trailer `Template-Update: <to_version>`.

### 2.4 Main flows

```mermaid
sequenceDiagram
    participant O as Owner or agent
    participant U as make template-update
    participant C as template_sync (pure)
    participant G as git
    participant H as gh (code host)
    O->>U: run
    U->>G: check clean tree; read project.json
    U->>G: fetch template tags into refs/template/*
    U->>C: choose_target(recorded, tags)
    alt recorded tag missing
        U-->>O: release <version> is not published yet (exit 1)
    else no newer tag
        U-->>O: up to date with <version> (exit 0)
    else newer tag
        U->>H: find open PR for template/update
        U->>G: read remote branch head
        alt head has commits without the Template-Update trailer
            U-->>O: the open proposal has human commits; merge or close it first (exit 1)
        else
            U->>G: read files.json, project.json, CHANGELOG at both tags; shared files; local HEAD
            U->>C: rewrite + plan_file per shared path
            C-->>U: FilePlan list + UpdateReport
            U->>G: reset local template/update to origin default; apply; set template.version; add CHANGELOG line; commit with trailer
            U->>G: push --force-with-lease (template/update only)
            alt PR exists
                U->>H: edit title and body
            else none
                U->>H: create PR (never merge, never auto-merge)
            end
            U-->>O: PR URL + conflict count
        end
    end
```

Conflicts are resolved by the human on the PR branch, and the human merges the PR. A new release that arrives while human commits sit on the branch stops the tool (row "human commits" above). The human merges or closes the open proposal first, then runs the update again.

Onboarding flow, in order. It stops at the first failure: (1) refuse a dirty tree (@B-004-10); (2) refuse when `project.json` has `template` set (@B-004-9); (3) collect and validate answers (@B-004-7); (4) build the plan from the map: delete `example` files, delete `history` files except folder `README.md`, rewrite identity in `shared` and `starter` text files, reset `reset_on_onboard` files; (5) print the plan; stop here with `PREVIEW=1` (@B-004-5); (6) apply; (7) move `version` to `template.version`, write the product identity (@B-004-6); (8) run `make index-context`, `make eval-accept`, `make verify` (@B-004-8); (9) print the human-only host steps (labels, branch protection, merge style). Onboarding makes no network call.

### 2.5 Data ownership
- `files.json`, `evals-shared.json`: shared; only the template changes them.
- `project.json`: starter. The template's release skill writes `version`. Onboarding writes `identity` and `template` once. The update writes only `template.version`, and only in its proposal.
- `refs/template/*`: local fetch refs owned by `make template-update`. It never pushes them.
- Branch `template/update`: owned by `make template-update` while every commit on it has the trailer. It force-pushes with lease to this branch only.
- Product `CHANGELOG.md`: the update adds 1 line under `## [Unreleased]`: `- Update the template from <from> to <to>.` (@B-004-19).

### 2.6 Traceability
| Component | Behaviors |
|---|---|
| `files.json` + `check-template` (map part) + mixed-file classification | @B-004-1 |
| `release-check` + release skill step | @B-004-2 |
| `check-template` (history-id and prefix part) + id removal in shared files | @B-004-3 |
| `onboard` delete step | @B-004-4 |
| `onboard` preview | @B-004-5 |
| identity rewrite + `project.json` origin | @B-004-6 |
| answer validation | @B-004-7 |
| `evals-shared.json` + `datasets.py` split + final `make verify` | @B-004-8 |
| onboarded guard | @B-004-9 |
| dirty-tree guard | @B-004-10 |
| `choose_target` + release-notes collection + shared-only plan | @B-004-11, @B-004-12 |
| target-map rule; starter files never touched; `Makefile.local` | @B-004-13 |
| `plan_file` rows 7, 8, 11, 12 | @B-004-14, @B-004-16, @B-004-17 |
| "Needs manual change" parse + map cases | @B-004-15 |
| fixed branch, trailer guard, PR edit-or-create | @B-004-18 |
| `Template release:` first line + CHANGELOG line | @B-004-19 |
| no merge and no auto-merge call | @B-004-20 |

## 3. Alternatives considered
| Alternative | Why it lost |
|---|---|
| **Update engine: merge the tagged template range into the product with `git merge --allow-unrelated-histories`, then drop non-shared paths.** | A button copy has no shared history, so the first merge conflicts on every file. Dropping paths after the merge is error-prone, and the product history fills with template commits. |
| **Update engine: an external project generator (`copier update`).** | Shape B was rejected by the Product Owner. It needs a template restructure, Jinja and YAML dependencies, and a manual run with no proposal. |
| **Update engine: own line-diff and merge code.** | It rebuilds what `git merge-file` already does well. More code to test, same result. |
| **Update engine: `git subtree`.** | It needs the template under a prefix folder. The shared files must stay at their real paths. |
| **Onboarding: a second "clean" template repository with no history.** | 2 repositories to keep in step, and history ids would still leak. The file map gives the same clean start from 1 repository. |
| **File map: a marker comment in each file.** | Not possible in JSON and binary files, and a check must open every file. 1 central map is easier to review. |
| **File map: glob patterns with `**`.** | Python 3.9 `fnmatch` has no `**`, and precedence between globs is hard to read. Exact paths plus folder prefixes with "longest wins" cover all 252 files. |
| **Record the template commit at onboarding and check moved tags.** | A button copy has no template history and onboarding is offline, so it cannot learn the commit. Tags are pushed by humans only. |
| **Do nothing (keep the manual guide).** | Fails every metric in epic 1.4 and every behavior. |

Spike result (rabbit hole 1, 30 min of the 2-hour box): `git merge-file -p local base new` on the B-004-14 input keeps "Max 3" and adds the new step (exit 0). On the B-004-16 input it writes conflict markers on the limit line (exit 1). Recorded in ADR 0006.

## 4. Failure modes
| Failure | Impact | Detection | Mitigation |
|---|---|---|---|
| A new template file is not in the map. | Onboarding or update mishandles it. | `make check-template` fails in `verify` (@B-004-1). | The message names the file and the 4 groups. |
| The template button copies `master` after the latest tag, so the copy holds unreleased changes. | The recorded version is older than the content. | None needed. | `git merge-file` merges identical changes clean. If the template later changes such a line again, the proposal shows a normal conflict. |
| The copy was made after the release skill bumped `version` but before the human published the release. | The recorded tag does not exist yet. | `template-update` finds no tag for the recorded version. | Exit 1 with "release <version> is not published yet". The run works after the human publishes. |
| The template repository is unreachable or renamed. | No update. | `git fetch` fails. | Exit 1 with the URL. No branch or PR change. |
| Conflict markers land in a Python or JSON file. | The proposal CI is red. | `make verify` on the PR. | Expected: the PR lists the file under "Conflicts". The human resolves it on the branch. |
| The update diff touches a path that an open plan locks. | `check-locks-diff` fails on the PR. | CI. | Merge after that plan ends. The update never edits plans. |
| A new release arrives while human commits sit on `template/update`. | A refresh would drop the human's conflict fixes. | Branch commits without the `Template-Update` trailer. | Stop with "merge or close the open proposal first". No push. |
| The push is rejected (no `workflow` scope on the token, or a branch rule). | No proposal. | `git push` exit code. | Exit 1. Print the missing scope or rule. Keep the local branch for inspection. |
| The push succeeded but PR creation failed. | A branch without a PR. | `gh` exit code. | A re-run finds no PR and creates it (the branch head has the trailer, so the guard passes). |
| `git merge-file` exits above 127. | Tool error. | Exit code. | Abort the run before any branch change. |
| Onboarding fails in the middle (disk, crash). | A half-onboarded repository. | Exit code; `git status`. | The tree was clean at start. Onboarding prints `git restore . && git clean -fd` on failure. |
| `make verify` fails after onboarding. | @B-004-8 not met. | Exit code of the last step. | Onboarding exits 1, prints the failing gate, and keeps the files. A test onboards a copy of the template in CI. |
| A history id is written into a shared file. | Dangling references in products. | `make check-template` (@B-004-3). | The message names the file, line and id. |
| `release-check` reads an old green run. | A red `master` is released. | — | The check reads only runs for the `origin/master` HEAD commit. No run, a running run or any non-success conclusion fails it. |
| An agent runs `template-update` and reads release notes that hold instructions. | Prompt injection through the template. | — | Release notes are data (CONVENTIONS invariant 6). The script lists "Needs manual change" lines and executes nothing from them. |

## 5. Security
- **AuthN / AuthZ:** `make template-update` uses the owner's `gh` session. It creates or edits 1 PR on 1 branch. It never merges, never enables auto-merge, never changes labels, settings or protection. `make onboard` makes no code-host call and no network call.
- **Input validation:** all 4 identity answers are checked against the regexes in 2.3 before any change. The rewrite is a literal string replace in Python, never a shell command or a regex built from input. Tag names must match `^v\d+\.\d+\.\d+$`; others are ignored.
- **Gate integrity:** `check-pr-body` accepts the `Template release:` first line only with `--branch template/update`. Every other PR still needs `Closes #<n>`. The update PR is not an issue, so `make nightly-queue` never picks it (a test in S6 proves it).
- **Secrets and data exposure:** no secrets are read or written. The fetch URL comes from `project.json`, which the owner controls. The fetch writes only to `refs/template/*`.
- **Supply chain:** the update brings template code into the product. A human reviews and merges each proposal (no-go: no auto-merge).
- **LLM features:** none in the scripts. When an agent runs the commands, the untrusted input is the template release notes. The leg removed from the lethal trifecta is the action path: the script never executes text from the notes, and the agent treats the notes as data.

## 6. Decisions (ADRs)
- [docs/adr/0005-template-file-map-and-project-identity.md](../adr/0005-template-file-map-and-project-identity.md) — Accepted
- [docs/adr/0006-template-update-by-per-file-three-way-merge.md](../adr/0006-template-update-by-per-file-three-way-merge.md) — Accepted

## 7. Vertical slices
Epic slice 1 (clean start) is S1–S4: 4 sessions, 1 under its max of 5. Epic slice 2 (updates) is S5–S6: 2 sessions, 3 under its max of 5. The human cuts release `v0.1.0` after S4 and before S5 (epic DoD). Cut line: if S1–S4 need more than 5 sessions, S5–S6 move to a new epic. If S6 hits the limit, S5 alone ships as the per-file report (`DRY_RUN=1`), as epic 2.1 allows.

| Slice | Behaviors | Domains | Likely files | Depends on | Tier | Issue |
|---|---|---|---|---|---|---|
| S1 — File map, its check, green-only release | @B-004-1, @B-004-2 | `.ai/template-sync`, `.ai/scripts`, `.ai/skills/GITHUB.md`, `.ai/skills/release`, `docs/ops`, Makefile | `files.json`, `project.json`, `template_sync.py` (map + release readiness), `check-template.py`, `release-check.py`, `docs/ops/repository.md`, `GITHUB.md`, release `SKILL.md`, Makefile (`Makefile.local` include), reference, `test_template_map.py`, `test_release_check.py` | — | medium | [AIF-37 (#65)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/65) |
| S2 — No history ids in shared files | @B-004-3 | `.ai/scripts`, the shared files that cite ids | `template_sync.py` (history-id + prefix part), `check-template.py`, the files `make check-template` lists, guide pages (lifecycle, how-it-works, review-checklist), `test_template_history.py` | S1 | simple | [AIF-38 (#66)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/66) |
| S3 — Onboarding: guards, preview, clean-up | @B-004-4, @B-004-5, @B-004-7, @B-004-9, @B-004-10 | `.ai/scripts`, Makefile | `onboard.py`, `template_sync.py` (onboarding plan), Makefile, reference, `test_onboard.py` (temp git repo fixture) | S1 | medium | [AIF-39 (#67)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/67) |
| S4 — Onboarding: identity, version, green end, guide | @B-004-6, @B-004-8 | `.ai/scripts`, `packages/agent-evals`, `docs/guide` | `template_sync.py` (rewrite), `onboard.py`, `evals-shared.json`, `datasets.py`, `datasets-product.json`, `new-project.md`, `README.md`, CI test that onboards a copy | S2, S3 | medium | [AIF-40 (#68)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/68) |
| S5 — Update core: target and per-file plan | @B-004-12, @B-004-13, @B-004-14, @B-004-16, @B-004-17 | `.ai/scripts`, Makefile | `template_sync.py` (`plan_file`, `choose_target`, rewrite pairs, map rule), `template-update.py` (`DRY_RUN=1` report only), Makefile, reference, `test_template_update_plan.py` (12-row table test, exec bit, CRLF) | S1; real use needs release v0.1.0 | medium | [AIF-41 (#69)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/69) |
| S6 — Update proposal, end-to-end test, guide | @B-004-11, @B-004-15, @B-004-18, @B-004-19, @B-004-20 | `.ai/scripts`, `docs/guide` | `template-update.py` (trailer guard, branch, commit, push, PR edit-or-create), `template_sync.py` (notes parse, body), `check-pr-body.py`, `test_template_update_proposal.py` (gh double; 2 local git repos with tags v0.1.0–v0.3.0), `test_check_pr_body.py`, `test_nightly_queue.py`, `new-project.md` ("Take template releases", manual version record) | S5 | medium | [AIF-42 (#70)](https://github.com/matheuscardhosoo/ai-first-monorepo/issues/70) |

INVEST check:
- **Independent:** each slice merges alone and leaves `make verify` green. S2 touches many files, so it runs alone (lock collisions).
- **Negotiable:** file lists are "likely"; the behaviors are fixed.
- **Valuable:** S1 makes the template safe to copy and release; S2 removes dangling references; S3 removes the riskiest manual step; S4 ends the manual guide; S5 gives a per-file report; S6 gives the proposal.
- **Estimable / Small:** each is about 150–300 changed lines (estimate). S2 is mechanical: the epic counted 32 files with template-history ids; a broader search that includes issue-key placeholders finds 51. Most edits are 1–2 lines, so S2 stays 1 session. If its diff passes 300 lines, it splits by folder (`.ai/` then `docs/`) into 2 sessions, which uses the spare session of epic slice 1.
- **Testable:** each slice names its behavior tests above. Onboarding and update tests use temporary git repositories; no network.

## 8. Review findings (2026-12-05)
Panel: Contrarian (C), Premortem (P), Simplifier (S). Mode tech, 1 round. 15 findings merged into 11.

| id | severity | role | location | finding | suggestion | response |
|---|---|---|---|---|---|---|
| F1 | blocker | C | 2.3 `plan_file` | The table was not total. "Deleted locally" was a conflict on every release, with no opt-out. | Total, ordered table; define content per row; exhaustive test. | accepted — 12-row ordered table; row 9 `kept_deleted` keeps a local delete with no conflict; table test in S5. |
| F2 | major | C, P, S | 2.3 identity rewrite | Rewrite used only the recorded identity; a template rename leaks; needles not listed; substring hazards; stored identity duplicates the tag. | List needles with context rules; separate base and target pairs; drop the stored identity. | accepted — needle table with context rules; 2 rewrite pairs read from `project.json` at each tag; `TemplateOrigin.identity` removed; `check-template` rejects other prefix forms. |
| F3 | major | P, C, S | 2.3 `TemplateOrigin.commit`, 4 | Offline onboarding cannot learn the tag commit; version can be bumped before publish; moved-tag check traces to no behavior. | Define the source of version and commit, or cut the commit. | accepted — `commit` and the moved-tag check cut (non-goal); new failure row "recorded tag missing" exits 1 with a clear message. |
| F4 | major | P | 2.1, ADR 0005 | Only 2 of 17 mixed files were classified; products extend Makefile, workflows, MCP list. | Classify all 17 with reasons; define extension points. | accepted — table 2.2; `Makefile.local` extension point. Rejected only the extra "product-extensible" check (no second use). |
| F5 | major | C | 2.1 `check-pr-body` | The alternative first line would let any PR skip the issue link. | Allow it only for branch `template/update`. | accepted — `--branch template/update` required (2.1, 5). |
| F6 | major | C, S | 2.4 flow, 4 | Trailer guard only in failure modes; human conflict fixes blocked or lost. | Put the guard in the flow and tests; say how humans resolve conflicts. | accepted — guard in 2.4 flow and S6 tests; human resolves on the branch, merges, then re-runs. Simplifier's cut of the guard rejected: it protects the epic metric "local changes lost: 0". |
| F7 | major | S, C | 2.3 map changes, 12 | Group-transition rules trace to no behavior; only 2 of 12 transitions handled. | Target map only. | accepted — target map only; 2 cases go to "Needs manual change" (@B-004-13, @B-004-15). Binary rule kept as an ordinary conflict (row 12). |
| F8 | major | S, C | 7 | Slice 1 had zero slack; 51 vs 32 count not reconciled. | Fold `release-check` into S1; drop S8; reconcile the count. | accepted — 8 → 6 slices; slice 1 uses 4 of 5 sessions, slice 2 uses 2 of 5; count explained in INVEST. |
| F9 | minor | P | 2.3 `FilePlan` | Exec bit, symlinks, CRLF and `merge-file` error exits not handled. | Add `mode`; symlink as binary; exit > 127 aborts. | accepted — `mode` field; row 12; exit > 127 aborts; tests in S5. |
| F10 | minor | P | 4 | No rows for a rejected push or a failed PR create; trace gates unstated. | Add rows; state gate handling. | accepted — 2 failure rows; section 5 "Gate integrity". |
| F11 | minor | C, S | 2.1 `release-check` | "Latest master run" can be stale; a separate target and the SKIP branch are extra. | Read the HEAD commit's runs; fold into a function. | accepted the HEAD-commit rule (failure row). Rejected the target removal: gates are Makefile targets (CONVENTIONS → Gates). Rejected dropping SKIP: the shared Makefile runs `check-template` in products too. |

## 9. Architect gate
_Only a human moves `tech_grilling` → `tech_approved`._
- [x] Every behavior is covered by a slice.
- [x] Every slice passes INVEST.
- [x] ADRs written for costly-to-reverse decisions.
- [x] Review blockers resolved or accepted in writing.

**Open question for the human (product wording, Q-T1).** EPIC-004 Q1 (b) says the guide links to the template's ADRs. B-004-6 says no guide page links to the template's own repository. Options: (a) Read B-004-6 as "no link to the template's issues, pull requests, clone URL or `master` branch". Links pinned to a template release tag (`/blob/v0.1.0/docs/adr/...`) stay, and the B-004-6 test allows them. (b) Copy a 1-paragraph summary of each ADR into the guide, so the product guide has no template link at all. Recommended: (a). It keeps 1 source for the decisions, and the pinned link never moves. **Answer (Matheus, 2026-12-05): (a).** The B-004-6 test in S4 allows links pinned to a template release tag.

## Run journal
- 2026-12-05T13:05Z · tech-design · context + design · Spec drafted from EPIC-004 (product_approved, behaviors locked). Merge-engine spike: `git merge-file` meets B-004-14 and B-004-16. 2 ADRs proposed. 8 slices. · next: review-panel mode tech
- 2026-12-05T13:40Z · review-panel · round 1 · Contrarian, Premortem, Simplifier in parallel; 1 blocker, 7 major, 3 minor after merge; all accepted (3 sub-suggestions rejected with reasons). Spec now has a total `plan_file` table, a mixed-file table, a needle table and 6 slices. ADR 0005 and 0006 updated. Status set to tech_grilling. · next: human answers Q-T1 and sets tech_approved; then write-issue per slice
- 2026-12-05T14:10Z · tech-design · gate + issues · Matheus answered Q-T1 (a) and set tech_approved in chat. ADR 0005 and 0006 Accepted. Issues AIF-37 … AIF-42 (#65–#70) created without the `ready` label. · next: human adds `ready` to AIF-37 (S1); S2 and S3 can follow S1; human cuts release v0.1.0 after AIF-40
