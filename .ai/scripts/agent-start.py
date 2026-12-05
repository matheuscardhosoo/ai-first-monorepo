#!/usr/bin/env python3
"""make agent-start ISSUE=<n>: one git worktree per plan (SPEC-AIF-12 section 1, slice S3).

Steps 1-5 are all-or-nothing, and so is the setup that follows them:
  1. check_ready     the issue has the `ready` label
  2. fetch           git fetch origin master
  3. add_worktree    git worktree add -b <branch> ../<repo>-wt/<plan-id> origin/master
  4. write_plan      docs/plans/<plan-id>.md from the template, locked_files from the issue's Scope
  5. acquire_locks   lock every locked file in origin's refs/ai-locks/*
  then setup         make index-context, the code graph build (when `.codegraph/` is used)
                     and the MCP config generator, inside the new worktree. Caches are
                     never copied: each worktree builds its own `.ai/cache/`.
On any failure the run releases its locks, removes its worktree and deletes its branch.
It only undoes what it created. Finally it prints the worktree path.

Exit 0 ok, 1 refused (not ready, lock conflict, path or branch exists), 2 usage or
local error, 3 origin or GitHub unreachable.
"""

import datetime as dt
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, TextIO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_registry  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(".ai", "templates", "03-execution-plan.md")
STEPS = ("check_ready", "fetch", "add_worktree", "write_plan", "acquire_locks")
# Run inside the new worktree. The code graph step runs only when the main checkout uses
# `.codegraph/` and the worktree's Makefile has the target (Q4 answer A: rebuild per worktree).
DEFAULT_SETUP: List[List[str]] = [["make", "index-context"], ["make", "install-agents"]]
CODE_GRAPH_SETUP = ["make", "code-index"]


def _load_queue_helpers():
    spec = importlib.util.spec_from_file_location("nightly_queue", os.path.join(HERE, "nightly-queue.py"))
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load nightly-queue.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("nightly_queue", module)
    spec.loader.exec_module(module)
    return module


_queue = _load_queue_helpers()


class StartError(RuntimeError):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


@dataclass
class Issue:
    number: int
    title: str
    labels: List[str]
    body: str


def fetch_issue_gh(number: int) -> Issue:
    """Read the issue with gh's REST API (GraphQL is blocked in some sandboxes)."""
    try:
        shown = subprocess.run(["gh", "api", f"repos/{{owner}}/{{repo}}/issues/{number}"],
                               check=True, capture_output=True, text=True, timeout=30)
        data = json.loads(shown.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise StartError(f"cannot read issue #{number} from GitHub: {exc}", 3) from None
    labels = [label.get("name", "") for label in data.get("labels", []) if isinstance(label, dict)]
    return Issue(number=number, title=str(data.get("title", "")), labels=labels, body=str(data.get("body") or ""))


def _git(cwd: str, args: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def _must(result: "subprocess.CompletedProcess[str]", what: str, code: int = 2) -> str:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise StartError(f"{what} failed: {detail[-1] if detail else 'exit ' + str(result.returncode)}", code)
    return result.stdout.strip()


def main_checkout(repo: str) -> str:
    """The main checkout, also when `repo` is itself a linked worktree."""
    common = _must(_git(repo, ["rev-parse", "--path-format=absolute", "--git-common-dir"]), "git rev-parse")
    return os.path.dirname(common.rstrip("/"))


def worktree_root(repo: str) -> str:
    """`../<repo>-wt`, next to the main checkout (spec section 1)."""
    main = main_checkout(repo)
    return os.path.join(os.path.dirname(main), os.path.basename(main) + "-wt")


def scope_steps(body: str) -> List[str]:
    """Numbered items of the issue's `## Scope`, without their `— files/verify` tails."""
    scope = _queue._SCOPE.search(body)
    steps = []
    for line in (scope.group(1) if scope else "").splitlines():
        match = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if match:
            steps.append(re.split(r"\s+—\s+(?:files|verify):", match.group(1))[0].strip())
    return steps


def render_plan(template: str, plan_id: str, issue: Issue, paths: Sequence[str], agent: str, now: str) -> str:
    """Fill the template's frontmatter, locked_files, title and steps."""
    fields = {"plan_id": plan_id, "issue": f"#{issue.number}", "status": "in_progress",
              "agent_id": agent, "created_at": now}
    text = template
    for key, value in fields.items():
        text = re.sub(rf'^{key}:.*$', f'{key}: "{value}"', text, count=1, flags=re.MULTILINE)
    locks = "".join(f'  - path: "{p}"\n    mode: "exclusive"\n    acquired_at: "{now}"\n' for p in paths)
    text = re.sub(r"^locked_files:\n(?:  .*\n)*", "locked_files:\n" + locks, text, count=1, flags=re.MULTILINE)
    summary = issue.title.split(":", 1)[1].strip() if ":" in issue.title else issue.title
    text = re.sub(r"^# Execution plan:.*$", f"# Execution plan: {summary}", text, count=1, flags=re.MULTILINE)
    steps = scope_steps(issue.body) or ["[action]"]
    rendered = "".join(f"- [ ] **Step {i}:** {s}\n" for i, s in enumerate(steps, 1))
    text = re.sub(r"(^## 4\. Steps\n)(?:- \[ \].*\n)*", lambda m: m.group(1) + rendered, text,
                  count=1, flags=re.MULTILINE)
    return text


def next_plan_id(repo: str, ident: str, remote: str = "origin") -> str:
    """PLAN-<ident>-NN with the first NN no plan uses yet (PR 55 review F3).

    Taken numbers come from the plans on <remote>/master, the main checkout's
    docs/plans/ and the plans that hold registry locks. A rerun for the same issue
    never overwrites an earlier plan. A leftover worktree folder is not skipped:
    add_worktree refuses it, so nothing in it is touched.
    """
    pattern = re.compile(rf"^PLAN-{re.escape(ident)}-(\d+)(?:\.md)?$")
    names: List[str] = []
    listed = _git(repo, ["ls-tree", "--name-only", f"{remote}/master", "docs/plans/"])
    if listed.returncode == 0:
        names += [os.path.basename(n) for n in listed.stdout.splitlines()]
    plans_dir = os.path.join(repo, "docs", "plans")
    if os.path.isdir(plans_dir):
        names += os.listdir(plans_dir)
    try:
        names += [e.record.plan for e in lock_registry.read_registry(repo, remote).values() if not e.malformed]
    except lock_registry.RegistryUnavailable as exc:
        raise StartError(f"{exc}; fail closed, no lock was taken", 3) from None
    except lock_registry.RegistryError as exc:
        raise StartError(str(exc), 2) from None
    taken = [int(m.group(1)) for m in (pattern.match(n) for n in names) if m]
    return f"PLAN-{ident}-{max(taken, default=0) + 1:02d}"


@dataclass
class Start:
    repo: str
    number: int
    fetch_issue: Callable[[int], Issue] = fetch_issue_gh
    setup_commands: Optional[List[List[str]]] = None
    agent: str = ""
    remote: str = "origin"
    out: TextIO = field(default_factory=lambda: sys.stdout)
    clock: Callable[[], dt.datetime] = lock_registry.utcnow

    issue: Optional[Issue] = None
    ident: str = ""
    plan_id: str = ""
    branch: str = ""
    path: str = ""
    created_worktree: bool = False
    created_branch: bool = False
    locked: bool = False

    # --- the five steps --------------------------------------------------------

    def check_ready(self) -> None:
        issue = self.fetch_issue(self.number)
        if "ready" not in issue.labels:
            raise StartError(f"issue #{self.number} has no `ready` label; a human adds it")
        self.issue = issue
        self.ident = _queue.issue_id({"number": issue.number, "title": issue.title})
        self.branch = _queue.proposed_branch(self.ident, issue.title)

    def fetch(self) -> None:
        _must(_git(self.repo, ["fetch", "--quiet", self.remote, "master"]), f"git fetch {self.remote} master", 3)
        # The plan id is chosen after the fetch, so a plan already merged to master counts.
        self.plan_id = next_plan_id(self.repo, self.ident, self.remote)
        # A rerun gets its own branch (PR 55 re-review R2): the first run's branch is kept,
        # never deleted, and `<branch>-NN` matches the plan number.
        number = self.plan_id.rsplit("-", 1)[1]
        if number != "01":
            self.branch = f"{self.branch}-{number}"
        self.path = os.path.join(worktree_root(self.repo), self.plan_id)

    def add_worktree(self) -> None:
        if os.path.lexists(self.path):
            raise StartError(f"{self.path} already exists; finish or remove it first (make agent-finish)")
        if _git(self.repo, ["rev-parse", "--verify", "--quiet", f"refs/heads/{self.branch}"]).returncode == 0:
            raise StartError(f"branch {self.branch} already exists; resume it or delete it first")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        added = _git(self.repo, ["worktree", "add", "-q", "-b", self.branch, self.path, f"{self.remote}/master"])
        # Record what exists, even on failure, so the rollback removes partial work.
        self.created_branch = _git(self.repo, ["rev-parse", "--verify", "--quiet",
                                               f"refs/heads/{self.branch}"]).returncode == 0
        self.created_worktree = os.path.isdir(self.path)
        _must(added, "git worktree add")

    def write_plan(self) -> None:
        assert self.issue is not None
        with open(os.path.join(self.path, TEMPLATE), encoding="utf-8") as f:
            template = f.read()
        plan_rel = f"docs/plans/{self.plan_id}.md"
        paths = sorted(_queue.paths_in_body(self.issue.body) | {plan_rel})
        now = lock_registry.format_time(self.clock())
        text = render_plan(template, self.plan_id, self.issue, paths, self.agent, now)
        os.makedirs(os.path.join(self.path, "docs", "plans"), exist_ok=True)
        with open(os.path.join(self.path, plan_rel), "w", encoding="utf-8") as f:
            f.write(text)

    def acquire_locks(self) -> None:
        plan_file = os.path.join(self.path, "docs", "plans", f"{self.plan_id}.md")
        paths, _ = lock_registry._read_plan(plan_file)
        try:
            lock_registry.acquire(self.path, self.plan_id, paths, agent=self.agent, branch=self.branch,
                                  remote=self.remote)
        except lock_registry.LockConflict as conflict:
            raise StartError(f"{conflict}; stop and report the holder") from None
        except lock_registry.RegistryUnavailable as exc:
            raise StartError(f"{exc}; fail closed, no lock was taken", 3) from None
        except lock_registry.RegistryError as exc:
            raise StartError(str(exc), 2) from None
        self.locked = True

    # --- setup and rollback ----------------------------------------------------

    def setup(self) -> None:
        os.makedirs(os.path.join(self.path, ".ai", "cache"), exist_ok=True)
        # The edit hook (.claude/hooks/before-edit.sh) reads the plan id from here when
        # AI_PLAN_ID is not set. `.ai/cache/` is git-ignored.
        with open(os.path.join(self.path, lock_registry.PLAN_ID_FILE), "w", encoding="utf-8") as f:
            f.write(self.plan_id + "\n")
        commands = list(DEFAULT_SETUP if self.setup_commands is None else self.setup_commands)
        if self.setup_commands is None and os.path.isdir(os.path.join(main_checkout(self.repo), ".codegraph")):
            has_target = _git(self.path, ["grep", "-q", "^code-index:", "--", "Makefile"]).returncode == 0
            if has_target:
                commands.append(CODE_GRAPH_SETUP)
            else:
                print("agent-start: .codegraph/ is used but the Makefile has no code-index target; skipped",
                      file=self.out)
        for command in commands:
            ran = subprocess.run(command, cwd=self.path, capture_output=True, text=True)
            _must(ran, " ".join(command))
        # Setup builds caches; it must not leave edits in tracked files (INDEX.json timestamps).
        changed = _git(self.path, ["diff", "--name-only"]).stdout.split()
        if changed:
            _must(_git(self.path, ["checkout", "--", *changed]), "git checkout")

    def rollback(self) -> List[str]:
        """Undo in reverse order; only what this run created. Returns problems it could not fix."""
        problems = []
        if self.locked:
            try:
                lock_registry.release(self.path if self.created_worktree else self.repo, self.plan_id,
                                      remote=self.remote)
                self.locked = False
            except lock_registry.RegistryError as exc:
                problems.append(f"locks of {self.plan_id} not released ({exc}); run make lock-release "
                                f"PLAN={self.plan_id}")
        if self.created_worktree:
            removed = _git(self.repo, ["worktree", "remove", "--force", self.path])
            if removed.returncode != 0:
                problems.append(f"worktree {self.path} not removed: {removed.stderr.strip()}")
            else:
                self.created_worktree = False
        if self.created_branch:
            deleted = _git(self.repo, ["branch", "-q", "-D", self.branch])
            if deleted.returncode != 0:
                problems.append(f"branch {self.branch} not deleted: {deleted.stderr.strip()}")
            else:
                self.created_branch = False
        return problems

    def run(self) -> str:
        try:
            for step in STEPS:
                getattr(self, step)()
            self.setup()
        except BaseException as exc:
            problems = self.rollback()
            for problem in problems:
                print(f"agent-start: rollback: {problem}", file=sys.stderr)
            if isinstance(exc, StartError):
                raise
            if isinstance(exc, Exception):
                raise StartError(f"{type(exc).__name__}: {exc}", 2) from exc
            raise
        return self.path


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or not args[0].strip().lstrip("#").isdigit():
        print("usage: make agent-start ISSUE=<number>", file=sys.stderr)
        return 2
    top = _git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print("agent-start: not inside a git repository", file=sys.stderr)
        return 2
    start = Start(top.stdout.strip(), int(args[0].strip().lstrip("#")), fetch_issue=fetch_issue_gh,
                  setup_commands=None, agent=os.environ.get("AI_AGENT_ID", ""))
    try:
        path = start.run()
    except StartError as exc:
        print(f"agent-start: {exc}", file=sys.stderr)
        print("agent-start: nothing was left behind (no worktree, branch, plan or lock)", file=sys.stderr)
        return exc.code
    print(f"agent-start: {start.plan_id} on branch {start.branch}")
    print(f"agent-start: worktree ready: {path}")
    print(f"agent-start: next: cd {path} && export AI_PLAN_ID={start.plan_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
