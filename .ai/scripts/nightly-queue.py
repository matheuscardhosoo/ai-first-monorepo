#!/usr/bin/env python3
"""Nightly work queue (@B-003-11, @B-003-12).

Prints a JSON list, one entry per open issue with the `ready` label:
    {"issue", "id", "state", "branch", "base", "order", "reason"}

States (read from the issue branch and its docs/plans/PLAN-<ID>-01.md):
    NEW          no branch on origin
    LIVE         plan checkpoint (`last_checkpoint`) is under 30 minutes old: another run works on it
    LOOP-OPEN    plan has a `## Review rounds` section whose last round is not finished
    DONE         plan status completed and no open review loop
    FAILED       plan status failed
    STALLED      a branch exists, the plan is not finished and its checkpoint is old: resume it
    NEEDS-HUMAN  label `needs-human`, or a STALLED issue that was already resumed 3 times

Order (`order` is 1-based, null = not picked tonight): open loops first (oldest issue first),
then STALLED, then NEW in dependency order ("depends on #n", "after #n", AIF-NN). At most 6 picks.

Base branch: an open PR keeps its base. Otherwise an issue stacks on the branch of a picked issue
it depends on or shares a real file with. Generated files (INDEX.json, MAP.md) never force a stack.
A stack holds at most 2 PRs; an issue that would go deeper waits for the next night.

Reads: `gh api` REST only (GraphQL is blocked in cloud runs), `git ls-remote`, `git show`.
The pure core is build_queue(); every read is injected so tests need no network.
"""

import datetime as dt
import importlib.util
import json
import os
import re
import subprocess
import sys
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple, TypedDict

DEFAULT_BRANCH = "master"
CAP = 6
LIVE_WINDOW = dt.timedelta(minutes=30)
MAX_RESUMES = 3
MAX_STACK_DEPTH = 2
GENERATED_FILES = frozenset({"INDEX.json", "MAP.md"})
FINISHED_VERDICTS = ("READY", "NEEDS-HUMAN", "FAILED")
OPEN_VERDICT = "FIX"

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("check_locks", os.path.join(_SCRIPT_DIR, "check-locks.py"))
assert _spec is not None and _spec.loader is not None
_check_locks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_check_locks)

ReadPlan = Callable[[str, str], Optional[str]]


class Entry(TypedDict):
    issue: int
    id: str
    state: str
    branch: str
    base: str
    order: Optional[int]
    reason: str


def _issue_prefix() -> str:
    """The issue key prefix of this repository: identity.issue_prefix in .ai/template-sync/project.json."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "template-sync", "project.json")
    with open(path, "r", encoding="utf-8") as handle:
        return str(json.load(handle)["identity"]["issue_prefix"])


ISSUE_PREFIX = _issue_prefix()
_KEY = re.escape(ISSUE_PREFIX) + r"-\d+"
_ID = re.compile(rf"^\s*({_KEY})\b")
# "Depends on: #45 (<PREFIX>-29), #48." reads to the end of the sentence; "after #n" reads one ref.
_DEP_LEAD = re.compile(rf"\bdepends on:?\s*([^\n.]*)|\bafter\s+(#\d+|{_KEY})", re.IGNORECASE)
_DEP_REF = re.compile(rf"#(\d+)|({_KEY})", re.IGNORECASE)
_BACKTICK = re.compile(r"`([^`\s]+)`")
_PATHLIKE = re.compile(r"^[\w.-]*(?:/[\w.-]+)+$")
# Bare names count only for root files; a bare `engine.py` is ambiguous and is skipped.
ROOT_FILES = frozenset({"Makefile", "AGENTS.md", "CLAUDE.md", "README.md", "CHANGELOG.md"}) | GENERATED_FILES
_SCOPE = re.compile(r"^##\s+Scope\b[^\n]*$(.*?)(?=^##\s|\Z)", re.MULTILINE | re.DOTALL)


def issue_id(issue: Mapping[str, object]) -> str:
    match = _ID.match(str(issue.get("title", "")))
    return match.group(1).upper() if match else f"ISSUE-{issue['number']}"


def proposed_branch(ident: str, title: str) -> str:
    summary = title.split(":", 1)[1] if ":" in title else title
    words = re.findall(r"[a-z0-9]+", summary.lower())[:4]
    return "-".join([ident.lower()] + words)


def paths_in_body(body: str) -> Set[str]:
    """Backticked file paths the issue will change.

    Reads only the `## Scope` section when there is one: "Context to load" lists files that
    are read, not edited. Commands, <placeholders> and ambiguous bare names are skipped.
    """
    scope = _SCOPE.search(body)
    text = scope.group(1) if scope else body
    found = set()
    for token in _BACKTICK.findall(text):
        token = token[2:] if token.startswith("./") else token
        if token in ROOT_FILES or _PATHLIKE.match(token):
            found.add(token)
    return found


def dependencies(body: str) -> List[str]:
    """Referenced issues as '#n' or 'AIF-NN' strings, in the order they appear."""
    refs: List[str] = []
    for lead in _DEP_LEAD.finditer(body):
        for number, aif in _DEP_REF.findall(lead.group(1) or lead.group(2)):
            ref = f"#{number}" if number else aif.upper()
            if ref not in refs:
                refs.append(ref)
    return refs


def _labels(issue: Mapping[str, object]) -> Set[str]:
    raw = issue.get("labels") or []
    assert isinstance(raw, list)
    return {str(label["name"]) if isinstance(label, dict) else str(label) for label in raw}


def _parse_time(value: str) -> Optional[dt.datetime]:
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def review_loop_open(plan_text: str) -> bool:
    """True when the plan has `## Review rounds` and its last round is not finished."""
    match = re.search(r"^## Review rounds[ \t]*$(.*?)(?=^## |\Z)", plan_text, re.MULTILINE | re.DOTALL)
    if not match:
        return False
    rounds = [line for line in match.group(1).splitlines() if line.strip().startswith(("-", "|"))]
    rounds = [line for line in rounds if not set(line.strip()) <= set("|-: ")]  # skip table rules
    if not rounds:
        return True  # section started, first round not written yet
    last = rounds[-1].upper()
    if any(re.search(rf"\b{re.escape(v)}\b", last) for v in FINISHED_VERDICTS):
        return False
    return True  # FIX, or a round written without a verdict (half-reviewed)


class _Plan:
    def __init__(self, text: Optional[str]):
        self.text = text or ""
        self.status = ""
        self.checkpoint: Optional[dt.datetime] = None
        self.resume_count = 0
        self.locked: Set[str] = set()
        if not text:
            return
        try:
            data = _check_locks.parse_frontmatter(text)
        except _check_locks.FrontmatterError:
            return
        self.status = str(data.get("status", "")) if isinstance(data.get("status"), str) else ""
        checkpoint = data.get("last_checkpoint")
        if isinstance(checkpoint, str):
            self.checkpoint = _parse_time(checkpoint)
        resumes = data.get("resume_count")
        if isinstance(resumes, str) and resumes.isdigit():
            self.resume_count = int(resumes)
        items = data.get("locked_files")
        if isinstance(items, list):
            for item in items:
                path = item.get("path", "") if isinstance(item, dict) else item
                if path:
                    self.locked.add(path)


def _classify(labels: Set[str], branch_exists: bool, plan: _Plan, now: dt.datetime) -> Tuple[str, str]:
    if "needs-human" in labels:
        return "NEEDS-HUMAN", "issue has the needs-human label"
    if not branch_exists:
        return "NEW", "no branch on origin"
    if plan.status == "failed":
        return "FAILED", "plan status is failed"
    if plan.checkpoint is not None and now - plan.checkpoint < LIVE_WINDOW:
        minutes = int((now - plan.checkpoint).total_seconds() // 60)
        return "LIVE", f"last checkpoint {minutes} min ago (< 30): another run is working"
    if review_loop_open(plan.text):
        return "LOOP-OPEN", "review loop has an unfinished round"
    if plan.status == "completed":
        return "DONE", "plan completed and no open review loop"
    if plan.resume_count >= MAX_RESUMES:
        return "NEEDS-HUMAN", f"stalled after {plan.resume_count} resumes (max {MAX_RESUMES})"
    if not plan.text:
        return "STALLED", "branch exists without a readable plan: resume"
    return "STALLED", f"plan {plan.status or 'without status'}, checkpoint older than 30 min: resume"


_RANK = {"LOOP-OPEN": 0, "STALLED": 1, "NEW": 2}


def build_queue(issues: Sequence[Mapping[str, object]], pulls: Sequence[Mapping[str, object]],
                remote_heads: Set[str], read_plan: ReadPlan, now: dt.datetime,
                default_branch: str = DEFAULT_BRANCH, cap: int = CAP) -> List[Entry]:
    """Classify, order and pick bases. Pure: every read is passed in."""
    pr_base: Dict[str, str] = {}
    for pull in pulls:
        head, base = pull.get("head"), pull.get("base")
        if isinstance(head, dict) and isinstance(base, dict):
            pr_base[str(head.get("ref"))] = str(base.get("ref"))

    entries: Dict[int, Entry] = {}
    files: Dict[int, Set[str]] = {}
    deps: Dict[int, List[int]] = {}
    real = [i for i in issues if "pull_request" not in i]
    by_id = {issue_id(i): int(str(i["number"])) for i in real}
    numbers = set(by_id.values())

    for issue in sorted(real, key=lambda i: int(str(i["number"]))):
        number = int(str(issue["number"]))
        ident = issue_id(issue)
        body = str(issue.get("body") or "")
        prefix = ident.lower()
        existing = sorted(h for h in remote_heads if h == prefix or h.startswith(prefix + "-"))
        branch = existing[0] if existing else proposed_branch(ident, str(issue.get("title", "")))
        plan = _Plan(read_plan(branch, ident) if existing else None)
        state, reason = _classify(_labels(issue), bool(existing), plan, now)
        entries[number] = Entry(issue=number, id=ident, state=state, branch=branch,
                                base=pr_base.get(branch, default_branch), order=None, reason=reason)
        files[number] = (plan.locked or paths_in_body(body)) - GENERATED_FILES
        refs = [int(r[1:]) if r.startswith("#") else by_id.get(r) for r in dependencies(body)]
        deps[number] = [r for r in refs if r is not None and r in numbers and r != number]

    # Topological order among actionable issues: rank first, then dependencies, then issue number.
    actionable = sorted((n for n, e in entries.items() if e["state"] in _RANK),
                        key=lambda n: (_RANK[entries[n]["state"]], n))
    sequence: List[int] = []
    visiting: Set[int] = set()

    def visit(n: int) -> None:
        if n in sequence or n in visiting:
            return
        visiting.add(n)
        for dep in sorted(deps[n]):
            if dep in actionable:
                visit(dep)
        visiting.discard(n)
        sequence.append(n)

    for n in actionable:
        visit(n)

    picked: List[int] = []
    parent: Dict[int, Optional[int]] = {}

    def depth(n: Optional[int]) -> int:
        return 0 if n is None else 1 + depth(parent[n])

    def chain(n: Optional[int]) -> Set[int]:
        return set() if n is None else {n} | chain(parent[n])

    for n in sequence:
        entry = entries[n]
        blocked = [d for d in deps[n] if entries[d]["state"] in _RANK and d not in picked]
        if blocked:
            entry["reason"] += f"; waits for #{blocked[0]} (not picked tonight)"
            continue
        if len(picked) >= cap:
            entry["reason"] += f"; over the nightly cap of {cap}"
            continue
        related = [p for p in picked if p in deps[n] or files[n] & files[p]]
        if entry["branch"] in pr_base or not related:
            parent[n] = None if entry["base"] == default_branch else next(
                (p for p in picked if entries[p]["branch"] == entry["base"]), None)
        else:
            base = related[-1]
            if any(p not in chain(base) for p in related):
                entry["reason"] += f"; overlaps #{related[0]} and #{base} on different stacks, waits"
                continue
            if depth(base) + 1 > MAX_STACK_DEPTH:
                entry["reason"] += f"; stack depth {MAX_STACK_DEPTH} reached on #{base}, waits for it to merge"
                continue
            parent[n] = base
            entry["base"] = entries[base]["branch"]
            shared = sorted(files[n] & files[base])
            why = f"shares {', '.join(shared)}" if shared else f"depends on #{base}"
            entry["reason"] += f"; stacked on #{base} ({why})"
        picked.append(n)
        entry["order"] = len(picked)

    return sorted(entries.values(), key=lambda e: (e["order"] is None, e["order"] or 0, e["issue"]))


# ---------- real reads (network) ----------

def _run(args: List[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def _gh_list(path: str) -> List[Dict[str, object]]:
    data = json.loads(_run(["gh", "api", "--paginate", "--slurp", path]))
    return [item for page in data for item in page]


def _remote_heads() -> Set[str]:
    heads = set()
    for line in _run(["git", "ls-remote", "--heads", "origin"]).splitlines():
        ref = line.split("\t")[-1]
        if ref.startswith("refs/heads/"):
            heads.add(ref[len("refs/heads/"):])
    return heads


def _read_plan(branch: str, ident: str) -> Optional[str]:
    try:
        return _run(["git", "show", f"origin/{branch}:docs/plans/PLAN-{ident}-01.md"])
    except subprocess.CalledProcessError:
        return None


def main(argv: Sequence[str]) -> int:
    try:
        subprocess.run(["git", "fetch", "--quiet", "origin"], check=False, capture_output=True)
        issues = _gh_list("repos/{owner}/{repo}/issues?state=open&labels=ready&per_page=100")
        pulls = _gh_list("repos/{owner}/{repo}/pulls?state=open&per_page=100")
        heads = _remote_heads()
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": f"cannot read GitHub or origin: {exc}"}), file=sys.stderr)
        return 2
    queue = build_queue(issues, pulls, heads, _read_plan, dt.datetime.now(dt.timezone.utc))
    print(json.dumps(queue, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
